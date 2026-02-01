import os
import numpy as np
from tree_sitter import Parser, Language, Query, QueryCursor
import tree_sitter_python
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
import textwrap
import re
from backend.dependency_analyzer import DependencyAnalyzer

# Initialize the parser and embedding model
PY_LANGUAGE = Language(tree_sitter_python.language())
parser = Parser(PY_LANGUAGE)
model = SentenceTransformer('all-MiniLM-L6-v2')

# Scope types we want to capture hierarchically
SCOPE_QUERY = """
    (function_definition) @func
    (class_definition) @class
    (for_statement) @for
    (while_statement) @while
    (if_statement) @if
    (with_statement) @with
    (try_statement) @try
"""

class SmartHollowEngine:
    def __init__(self):
        self.file_index = {}      # filepath -> list of root-level blocks (tree structure)
        self.file_contents = {}   # filepath -> raw content
        self.flat_blocks = {}     # filepath -> {block_id: block} for fast lookup
    
    def _get_scope_header(self, content, node):
        """Extract just the header/signature line(s) of a scope."""
        full_content = content[node.start_byte:node.end_byte]
        lines = full_content.split('\n')
        
        # For most scopes, the header is the first line
        # For classes/functions with decorators, we might want more
        header = lines[0].strip()
        
        # If it ends with ':', it's a complete header
        # Otherwise, grab lines until we hit ':'
        if not header.endswith(':'):
            header_lines = []
            for line in lines:
                header_lines.append(line.strip())
                if line.strip().endswith(':'):
                    break
            header = ' '.join(header_lines)
        
        return header
    
    def _build_scope_tree(self, content, root_node):
        """Build a hierarchical tree of all scopes in the file."""
        query = Query(PY_LANGUAGE, SCOPE_QUERY)
        cursor = QueryCursor(query)
        captures_dict = cursor.captures(root_node)
        
        # Flatten captures
        all_nodes = []
        for tag, nodes in captures_dict.items():
            for node in nodes:
                all_nodes.append({
                    'node': node,
                    'tag': tag,
                    'start': node.start_byte,
                    'end': node.end_byte
                })
        
        # Sort by start byte, then by size (larger first for proper nesting)
        all_nodes.sort(key=lambda x: (x['start'], -(x['end'] - x['start'])))
        
        # Build tree structure
        blocks = []
        block_counter = [0]  # Use list for mutable counter in nested function
        
        def create_block(node_info, parent_end=None):
            node = node_info['node']
            start_byte = node.start_byte
            end_byte = node.end_byte
            
            # Calculate indentation
            line_start = content.rfind('\n', 0, start_byte) + 1
            indent_prefix = content[line_start:start_byte]
            
            full_content = content[start_byte:end_byte]
            header = self._get_scope_header(content, node)
            
            # Extract docstring if present
            docstring = ""
            for child in node.children:
                if child.type == 'block':
                    for grandchild in child.children:
                        if grandchild.type == 'expression_statement':
                            for ggc in grandchild.children:
                                if ggc.type == 'string':
                                    docstring = content[ggc.start_byte:ggc.end_byte]
                                    break
                    break
            
            block_id = f"block_{block_counter[0]}"
            block_counter[0] += 1
            
            # Vectorize header + docstring
            text_to_embed = f"{header}\n{docstring}"
            vector = model.encode([text_to_embed])[0]
            
            block = {
                'id': block_id,
                'type': node_info['tag'],
                'header': header,
                'content': full_content,
                'indent_prefix': indent_prefix,
                'vector': vector,
                'start_byte': start_byte,
                'end_byte': end_byte,
                'children': []
            }
            
            return block
        
        def find_children(parent_start, parent_end, remaining_nodes):
            """Find all direct children of a parent scope."""
            children = []
            i = 0
            while i < len(remaining_nodes):
                node_info = remaining_nodes[i]
                # Check if this node is inside the parent
                if node_info['start'] >= parent_start and node_info['end'] <= parent_end:
                    # This is a child
                    child_block = create_block(node_info)
                    # Remove this node from remaining
                    remaining_nodes.pop(i)
                    # Find grandchildren
                    child_block['children'] = find_children(
                        node_info['start'], node_info['end'], remaining_nodes
                    )
                    children.append(child_block)
                    # Don't increment i since we popped
                else:
                    i += 1
            return children
        
        # Build root-level blocks (those not contained in any other)
        remaining = all_nodes.copy()
        while remaining:
            node_info = remaining.pop(0)
            block = create_block(node_info)
            block['children'] = find_children(node_info['start'], node_info['end'], remaining)
            blocks.append(block)
        
        return blocks
    
    def _flatten_blocks(self, blocks, result=None):
        """Flatten the tree into a dict for fast lookup."""
        if result is None:
            result = {}
        for block in blocks:
            result[block['id']] = block
            self._flatten_blocks(block['children'], result)
        return result
    
    def index_file(self, filepath):
        if not os.path.exists(filepath):
            return False
        
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
            self.file_contents[filepath] = content
        
        tree = parser.parse(bytes(content, 'utf-8'))
        root_node = tree.root_node
        
        blocks = self._build_scope_tree(content, root_node)
        self.file_index[filepath] = blocks
        self.flat_blocks[filepath] = self._flatten_blocks(blocks)
        
        return True
    
    def _score_blocks_recursive(self, blocks, query_vec, scores_dict):
        """Recursively score all blocks and their children."""
        for block in blocks:
            similarity = cosine_similarity(query_vec, [block['vector']])[0][0]
            scores_dict[block['id']] = similarity
            self._score_blocks_recursive(block['children'], query_vec, scores_dict)
    
    def _has_relevant_descendant(self, block, scores, threshold):
        """Check if this block or any of its descendants are relevant."""
        if scores.get(block['id'], 0) > threshold:
            return True
        for child in block['children']:
            if self._has_relevant_descendant(child, scores, threshold):
                return True
        return False
    
    def _render_block_recursive(self, block, scores, threshold=0.3):
        """
        Recursively render a block with hollow children.
        Hidden scopes are replaced with tags, expanded scopes show their content.
        """
        score = scores.get(block['id'], 0)
        is_directly_relevant = score > threshold
        has_relevant_child = self._has_relevant_descendant(block, scores, threshold)
        
        if not is_directly_relevant and not has_relevant_child:
            # Completely hidden - return just the header as a tag
            return f"<hidden_scope id='{block['id']}' type='{block['type']}'>{block['header']}</hidden_scope>"
        
        # Need to expand this block - show its content with children recursively processed
        if block['children']:
            # Get the block's full content
            content = block['content']
            
            # Sort children by start_byte (descending) to replace from end to start
            sorted_children = sorted(block['children'], key=lambda c: c['start_byte'], reverse=True)
            
            block_start = block['start_byte']
            
            for child in sorted_children:
                child_start = child['start_byte'] - block_start
                child_end = child['end_byte'] - block_start
                
                # Render the child (this is the tag or expanded content)
                child_render = self._render_block_recursive(child, scores, threshold)
                
                # Simply replace at the exact byte position
                content = content[:child_start] + child_render + content[child_end:]
            
            return content
        else:
            return block['content']
    
    def render_smart_view(self, filepath, query=None):
        blocks = self.file_index.get(filepath, [])
        if not blocks:
            if self.index_file(filepath):
                blocks = self.file_index.get(filepath, [])
            else:
                return f"# Error: File '{filepath}' not found or could not be indexed."
        
        # Score all blocks
        scores = {}
        if query:
            query_vec = model.encode([query])
            self._score_blocks_recursive(blocks, query_vec, scores)
        
        # Find the max score to use as reference
        max_score = max(scores.values()) if scores else 0
        threshold = min(0.3, max_score * 0.5) if max_score > 0 else 0.3
        
        output = [f"# FILE: {filepath} (Smart Hollow View)"]
        
        for block in blocks:
            rendered = self._render_block_recursive(block, scores, threshold)
            output.append(rendered)
        
        return '\n'.join(output)
    
    def expand_block(self, filepath, block_id):
        """Expand a specific block by ID."""
        flat = self.flat_blocks.get(filepath, {})
        if block_id not in flat:
            return f"# Error: Block '{block_id}' not found in '{filepath}'"
        
        target_block = flat[block_id]
        
        # Give this block and its children high scores
        scores = {block_id: 1.0}
        self._assign_scores_recursive(target_block['children'], scores, 1.0)
        
        output = [f"# FILE: {filepath} (Manual Expansion: {block_id})"]
        rendered = self._render_block_recursive(target_block, scores, threshold=0.0)
        output.append(rendered)
        
        return '\n'.join(output)
    
    def _assign_scores_recursive(self, blocks, scores, value):
        for block in blocks:
            scores[block['id']] = value
            self._assign_scores_recursive(block['children'], scores, value)
    
    def render_dependency_view(self, filepath, query):
        """
        Hybrid approach: Semantic search to find target, then dependency slice.
        
        Phase 1: Use semantic search to find the relevant SCOPE
        Phase 2: Score individual LINES within that scope
        Phase 3: Apply dependency slicing to show only related lines
        """
        
        # Ensure file is indexed
        if filepath not in self.file_index:
            if not self.index_file(filepath):
                return {"error": f"Could not index {filepath}"}
        
        content = self.file_contents[filepath]
        lines = content.split('\n')
        
        # PHASE 1: Find the most relevant scope using semantic search
        query_vec = model.encode([query])
        scores = {}
        self._score_blocks_recursive(self.file_index[filepath], query_vec, scores)
        
        if not scores:
            return {"error": "No blocks found in file"}
        
        # Find top-scoring block
        top_block_id = max(scores, key=scores.get)
        top_block = self.flat_blocks[filepath][top_block_id]
        top_score = scores[top_block_id]
        
        # PHASE 2: Score individual lines within the top block
        # Get line range for the top block
        start_line = top_block['start_byte']
        end_line = top_block['end_byte']
        
        # Convert byte offsets to line numbers
        byte_to_line = {}
        current_byte = 0
        for i, line in enumerate(lines):
            byte_to_line[current_byte] = i + 1
            current_byte += len(line) + 1  # +1 for newline
        
        # Find line numbers for the block
        block_start_line = 1
        block_end_line = len(lines)
        for byte, line_num in sorted(byte_to_line.items()):
            if byte <= start_line:
                block_start_line = line_num
            if byte <= end_line:
                block_end_line = line_num
        
        # Score each line within the block by embedding similarity
        line_scores = {}
        for line_num in range(block_start_line, block_end_line + 1):
            if line_num <= len(lines):
                line_text = lines[line_num - 1].strip()
                if line_text and not line_text.startswith('#'):
                    line_vec = model.encode([line_text])
                    score = cosine_similarity(query_vec, line_vec)[0][0]
                    line_scores[line_num] = score
        
        if not line_scores:
            # Fallback: use entire block
            target_lines = set(range(block_start_line, block_end_line + 1))
        else:
            # Find lines above threshold (top 30% of scores)
            if line_scores:
                threshold = sorted(line_scores.values(), reverse=True)[min(len(line_scores)//3, len(line_scores)-1)]
                target_lines = {ln for ln, sc in line_scores.items() if sc >= threshold}
            else:
                target_lines = set()
        
        # PHASE 3: Apply dependency slicing
        analyzer = DependencyAnalyzer(content)
        slice_result = analyzer.compute_slice(target_lines)
        
        visible_lines = slice_result['visible']
        
        # Build the sliced view
        output_lines = [f"# FILE: {filepath} (Dependency-Sliced View)"]
        output_lines.append(f"# Query: '{query}'")
        output_lines.append(f"# Target scope: {top_block['header'][:50]}...")
        output_lines.append(f"# Target lines: {sorted(target_lines)[:5]}{'...' if len(target_lines) > 5 else ''}")
        output_lines.append(f"# Visible lines: {len(visible_lines)} of {len(lines)}")
        output_lines.append("")
        
        # Group consecutive lines together, hide gaps
        prev_line = 0
        for line_num in sorted(visible_lines):
            if line_num > prev_line + 1:
                # There's a gap - show placeholder
                gap_size = line_num - prev_line - 1
                output_lines.append(f"    <hidden lines {prev_line + 1}-{line_num - 1} ({gap_size} lines)/>")
            
            if 1 <= line_num <= len(lines):
                output_lines.append(f"{line_num:4}: {lines[line_num - 1]}")
            prev_line = line_num
        
        # If there are lines after the last visible line
        if prev_line < len(lines):
            gap_size = len(lines) - prev_line
            output_lines.append(f"    <hidden lines {prev_line + 1}-{len(lines)} ({gap_size} lines)/>")
        
        return {
            "sliced_content": '\n'.join(output_lines),
            "target_block": top_block_id,
            "target_lines": list(target_lines),
            "backward_deps": list(slice_result['backward']),
            "forward_deps": list(slice_result['forward']),
            "visible_lines": list(visible_lines),
            "total_lines": len(lines),
            "reduction": f"{100 * (1 - len(visible_lines) / len(lines)):.1f}%"
        }
    
    def index_project(self, root_dir):
        """Recursively indexes all .py files in a project directory."""
        indexed_count = 0
        for root, _, files in os.walk(root_dir):
            if '.venv' in root or '__pycache__' in root or '.git' in root:
                continue
            for file in files:
                if file.endswith('.py'):
                    filepath = os.path.join(root, file)
                    if self.index_file(filepath):
                        indexed_count += 1
        return indexed_count
    
    def search_project(self, query, top_k=5):
        """Ranks all blocks across all indexed files and returns the top results."""
        if not self.file_index:
            return "No files indexed. Call index_project first."
        
        query_vec = model.encode([query])
        
        all_results = []
        for filepath, blocks in self.file_index.items():
            flat = self.flat_blocks.get(filepath, {})
            for block_id, block in flat.items():
                score = cosine_similarity(query_vec, [block['vector']])[0][0]
                all_results.append({
                    'filepath': filepath,
                    'block_id': block_id,
                    'label': block['header'],
                    'type': block['type'],
                    'score': score
                })
        
        all_results.sort(key=lambda x: x['score'], reverse=True)
        top_results = all_results[:top_k]
        
        output = [f"# PROJECT SEARCH RESULTS for: '{query}'"]
        for r in top_results:
            output.append(f"File: {r['filepath']} | Block: {r['block_id']} | Type: {r['type']} | Label: {r['label']} | Score: {r['score']:.2f}")
        
        return '\n'.join(output)
    
    def apply_edits(self, edits: list):
        """Apply multiple edits, handling stitching and re-indentation."""
        
        # Group edits by file
        edits_by_file = {}
        for edit in edits:
            fp = edit['filepath']
            if fp not in edits_by_file:
                edits_by_file[fp] = []
            edits_by_file[fp].append(edit)
        
        results = []
        
        for filepath, file_edits in edits_by_file.items():
            if filepath not in self.file_contents:
                results.append(f"Error: {filepath} not indexed")
                continue
            
            content = self.file_contents[filepath]
            flat_blocks = self.flat_blocks.get(filepath, {})
            
            # Validate and prepare edits
            valid_file_edits = []
            for edit in file_edits:
                block_id = edit['block_id']
                if block_id not in flat_blocks:
                    results.append(f"Error: Block {block_id} not found in {filepath}")
                    continue
                target_block = flat_blocks[block_id]
                valid_file_edits.append((target_block, edit['new_code']))
            
            # Sort by start_byte descending (edit from end to preserve offsets)
            valid_file_edits.sort(key=lambda x: x[0]['start_byte'], reverse=True)
            
            def stitch_placeholder(match, blocks_dict, line_indent=''):
                """Replace a hidden_scope tag with its original content, properly indented."""
                placeholder_id = match.group(1)
                if placeholder_id in blocks_dict:
                    block = blocks_dict[placeholder_id]
                    child_content = block['content']
                    # The block's content starts at column 0 (from tree-sitter)
                    # but internal lines have the original file indentation.
                    # We need to remove the block's indent_prefix from all lines
                    prefix = block['indent_prefix']
                    lines = child_content.split('\n')
                    result_lines = []
                    for i, line in enumerate(lines):
                        # Strip the block's original indent
                        if prefix and line.startswith(prefix):
                            stripped = line[len(prefix):]
                        elif i == 0:
                            # First line never has leading spaces in tree-sitter capture
                            stripped = line
                        else:
                            stripped = line
                        result_lines.append(stripped)
                    return '\n'.join(result_lines)
                return match.group(0)
            
            def stitch_with_indent(match, blocks_dict):
                """Wrapper that captures line indentation and applies to stitched content."""
                full_match = match.group(0)
                placeholder_id = match.group(1)
                
                # Find the indentation before this placeholder in the line
                # We'll handle this by indenting the returned content
                block = blocks_dict.get(placeholder_id)
                if not block:
                    return full_match
                
                child_content = block['content']
                prefix = block['indent_prefix']
                lines = child_content.split('\n')
                result_lines = []
                for i, line in enumerate(lines):
                    if prefix and line.startswith(prefix):
                        stripped = line[len(prefix):]
                    elif i == 0:
                        stripped = line
                    else:
                        stripped = line
                    result_lines.append(stripped)
                return '\n'.join(result_lines)
            
            new_content = content
            for target_block, incoming_code in valid_file_edits:
                # 0. Force dedent the agent's code
                dedented_incoming = textwrap.dedent(incoming_code)
                
                # 1. Stitch hidden_scope placeholders using block metadata for indentation
                def smart_stitch(text, blocks_dict, parent_block):
                    """
                    Process text line by line, replacing placeholders with original content.
                    Uses stored block metadata to compute correct indentation, regardless of
                    where the LLM placed the tag.
                    """
                    pattern = r"^\s*<hidden_scope id='([^']+)'[^>]*/?>(?:[^<]*</hidden_scope>)?$"
                    result_lines = []
                    for line in text.split('\n'):
                        m = re.match(pattern, line)
                        if m:
                            placeholder_id = m.group(1)
                            if placeholder_id in blocks_dict:
                                block = blocks_dict[placeholder_id]
                                child_content = block['content']
                                child_prefix = block['indent_prefix']
                                parent_prefix = parent_block['indent_prefix']
                                
                                # Compute relative indent: how much deeper is child than parent?
                                relative_indent = len(child_prefix) - len(parent_prefix)
                                relative_indent = max(0, relative_indent)  # Safety
                                indent_str = ' ' * relative_indent
                                
                                # Add blank line before stitched block for separation
                                if result_lines and result_lines[-1].strip() != '':
                                    result_lines.append('')
                                
                                child_lines = child_content.split('\n')
                                for i, child_line in enumerate(child_lines):
                                    # Strip the child's original file indent
                                    if child_prefix and child_line.startswith(child_prefix):
                                        stripped = child_line[len(child_prefix):]
                                    elif i == 0:
                                        stripped = child_line  # First line has no prefix
                                    else:
                                        stripped = child_line
                                    # Apply the computed relative indent
                                    if stripped.strip():  # Non-blank line
                                        result_lines.append(indent_str + stripped)
                                    else:  # Blank line - preserve as empty
                                        result_lines.append('')
                            else:
                                result_lines.append(line)
                        else:
                            result_lines.append(line)
                    return '\n'.join(result_lines)
                
                stitched = smart_stitch(dedented_incoming, flat_blocks, target_block)
                
                # Also handle block tags used as placeholders (less common)
                stitched = re.sub(
                    r"<block id='([^']+)'[^>]*>.*?</block>",
                    lambda m: stitch_placeholder(m, flat_blocks),
                    stitched,
                    flags=re.DOTALL
                )
                
                # 2. Re-indent to match original
                def indent_block(content, prefix):
                    if not prefix:
                        return content
                    lines = content.split('\n')
                    indented = [(prefix + line if line.strip() else line) for line in lines]
                    return '\n'.join(indented)
                
                re_indented = indent_block(stitched, target_block['indent_prefix'])
                
                # 3. Calculate line_start and replace
                line_start = target_block['start_byte'] - len(target_block['indent_prefix'])
                
                new_content = (
                    new_content[:line_start] +
                    re_indented +
                    new_content[target_block['end_byte']:]
                )
            
            # Write back
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(new_content)
            
            self.file_contents[filepath] = new_content
            self.index_file(filepath)  # Re-index
            
            results.append(f"Updated {len(valid_file_edits)} block(s) in {filepath}")
        
        return True, " | ".join(results)


# Singleton instance
engine = SmartHollowEngine()
