"""
Dependency Analyzer Prototype
Uses Tree-sitter to build def-use chains and compute program slices.
"""
from tree_sitter import Parser, Language, Query
import tree_sitter_python

# Initialize parser
PY_LANGUAGE = Language(tree_sitter_python.language())
parser = Parser(PY_LANGUAGE)


class DependencyAnalyzer:
    """Analyzes variable dependencies within a function/method."""
    
    def __init__(self, source_code: str):
        self.source = source_code
        self.source_bytes = source_code.encode('utf-8')
        self.tree = parser.parse(self.source_bytes)
        
        # Symbol table: {var_name: {'definitions': [(line, node)], 'uses': [(line, node)]}}
        self.symbols = {}
        
        # Line to nodes mapping
        self.line_to_nodes = {}
        
        self._build_symbol_table()
    
    def _get_node_text(self, node):
        return self.source_bytes[node.start_byte:node.end_byte].decode('utf-8')
    
    def _build_symbol_table(self):
        """Walk AST and collect all variable definitions and uses."""
        
        def walk(node, scope_path=""):
            # Track assignments (definitions)
            if node.type == 'assignment':
                # Left side is what's being defined
                left = node.child_by_field_name('left')
                if left and left.type == 'identifier':
                    var_name = self._get_node_text(left)
                    self._add_definition(var_name, left)
                
                # Right side contains uses
                right = node.child_by_field_name('right')
                if right:
                    self._collect_uses(right)
            
            # Track augmented assignments (+=, etc)
            elif node.type == 'augmented_assignment':
                left = node.child_by_field_name('left')
                if left and left.type == 'identifier':
                    var_name = self._get_node_text(left)
                    self._add_definition(var_name, left)
                    self._add_use(var_name, left)  # Also a use
                
                right = node.child_by_field_name('right')
                if right:
                    self._collect_uses(right)
            
            # Track for loop variables
            elif node.type == 'for_statement':
                left = node.child_by_field_name('left')
                if left and left.type == 'identifier':
                    var_name = self._get_node_text(left)
                    self._add_definition(var_name, left)
                elif left and left.type == 'tuple_pattern':
                    for child in left.children:
                        if child.type == 'identifier':
                            var_name = self._get_node_text(child)
                            self._add_definition(var_name, child)
                
                # The iterable is a use
                right = node.child_by_field_name('right')
                if right:
                    self._collect_uses(right)
            
            # Track function parameters as definitions
            elif node.type == 'parameters':
                for child in node.children:
                    if child.type == 'identifier':
                        var_name = self._get_node_text(child)
                        self._add_definition(var_name, child)
                    elif child.type == 'typed_parameter':
                        name_node = child.child_by_field_name('name') or child.children[0]
                        if name_node.type == 'identifier':
                            var_name = self._get_node_text(name_node)
                            self._add_definition(var_name, name_node)
            
            # Track standalone expressions (which contain uses)
            elif node.type == 'expression_statement':
                self._collect_uses(node)
            
            # Track return statements
            elif node.type == 'return_statement':
                self._collect_uses(node)
            
            # Track if conditions
            elif node.type in ('if_statement', 'elif_clause', 'while_statement'):
                cond = node.child_by_field_name('condition')
                if cond:
                    self._collect_uses(cond)
            
            # Recurse into children
            for child in node.children:
                walk(child, scope_path)
        
        walk(self.tree.root_node)
    
    def _add_definition(self, var_name, node):
        if var_name not in self.symbols:
            self.symbols[var_name] = {'definitions': [], 'uses': []}
        line = node.start_point[0] + 1
        self.symbols[var_name]['definitions'].append((line, node))
        
        if line not in self.line_to_nodes:
            self.line_to_nodes[line] = []
        self.line_to_nodes[line].append(('def', var_name, node))
    
    def _add_use(self, var_name, node):
        if var_name not in self.symbols:
            self.symbols[var_name] = {'definitions': [], 'uses': []}
        line = node.start_point[0] + 1
        self.symbols[var_name]['uses'].append((line, node))
        
        if line not in self.line_to_nodes:
            self.line_to_nodes[line] = []
        self.line_to_nodes[line].append(('use', var_name, node))
    
    def _collect_uses(self, node):
        """Recursively collect all identifier uses in a node."""
        if node.type == 'identifier':
            var_name = self._get_node_text(node)
            # Skip if it's a function name or attribute
            parent = node.parent
            if parent and parent.type == 'call':
                func = parent.child_by_field_name('function')
                if func == node:
                    return  # This is the function being called, not a variable use
            if parent and parent.type == 'attribute':
                if parent.children[0] != node:
                    return  # This is an attribute name, not the object
            
            self._add_use(var_name, node)
        
        for child in node.children:
            self._collect_uses(child)
    
    def get_backward_deps(self, target_lines: set) -> set:
        """Find all lines that target_lines depend on."""
        # Collect all variables used in target lines
        used_vars = set()
        for line in target_lines:
            if line in self.line_to_nodes:
                for entry in self.line_to_nodes[line]:
                    if entry[0] == 'use':
                        used_vars.add(entry[1])
        
        # Find definitions of those variables
        dep_lines = set()
        for var_name in used_vars:
            if var_name in self.symbols:
                for line, node in self.symbols[var_name]['definitions']:
                    if line < min(target_lines):  # Only definitions before target
                        dep_lines.add(line)
        
        return dep_lines
    
    def get_forward_deps(self, target_lines: set) -> set:
        """Find all lines that depend on target_lines."""
        # Collect all variables defined in target lines
        defined_vars = set()
        for line in target_lines:
            if line in self.line_to_nodes:
                for entry in self.line_to_nodes[line]:
                    if entry[0] == 'def':
                        defined_vars.add(entry[1])
        
        # Find uses of those variables
        dep_lines = set()
        for var_name in defined_vars:
            if var_name in self.symbols:
                for line, node in self.symbols[var_name]['uses']:
                    if line > max(target_lines):  # Only uses after target
                        dep_lines.add(line)
        
        return dep_lines
    
    def compute_slice(self, target_lines: set) -> dict:
        """Compute the full dependency slice for target lines."""
        backward = self.get_backward_deps(target_lines)
        forward = self.get_forward_deps(target_lines)
        
        return {
            'target': target_lines,
            'backward': backward,
            'forward': forward,
            'visible': backward | target_lines | forward
        }
    
    def print_analysis(self):
        """Print the symbol table for debugging."""
        print("=" * 60)
        print("SYMBOL TABLE")
        print("=" * 60)
        for var_name, info in sorted(self.symbols.items()):
            defs = [line for line, _ in info['definitions']]
            uses = [line for line, _ in info['uses']]
            if defs or uses:
                print(f"{var_name}:")
                print(f"  Defined on lines: {defs}")
                print(f"  Used on lines: {uses}")


# Test it on complex_demo.py
