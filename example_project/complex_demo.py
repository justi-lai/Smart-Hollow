import os
import time
import json
from datetime import datetime
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field

@dataclass
class DataRecord:
    id: str
    value: float
    timestamp: datetime
    metadata: Dict[str, Any] = field(default_factory=dict)

class DataPipeline:
    """Optimized for high-throughput currency processing. v2.0"""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.processed_count = 0
        self.error_count = 0
        self.cache = {}

    def process_batch(self, records: List[DataRecord], options: Optional[Dict] = None) -> Dict[str, Any]:
        """
        Process a batch of records with validation, transformation, and aggregation.
        This method has multiple levels of nesting for testing.
        """
        results = []
        errors = []
        options = options or {}

        # Validate configuration
        if not self.config.get('enabled', True):
            return {"status": "disabled", "results": [], "errors": []}

        # Process each record
        for record in records:
            try:
                # Validate record
                if record.value < 0:
                    if options.get('strict_mode', False):
                        raise ValueError(f"Negative value not allowed: {record.value}")
                    else:
                        record.value = abs(record.value)

                # Apply transformations based on type
                if record.metadata.get('type') == 'currency':
                    for currency, rate in self.config.get('exchange_rates', {}).items():
                        if record.metadata.get('currency') == currency:
                            record.value *= rate
                            break
                    else:
                        # Default conversion if no match
                        record.value *= 1.0

                elif record.metadata.get('type') == 'percentage':
                    if record.value > 1:
                        record.value = record.value / 100

                # Cache check
                cache_key = f"{record.id}_{record.timestamp.date()}"
                if cache_key in self.cache:
                    results.append(self.cache[cache_key])
                else:
                    processed = self._transform_record(record)
                    self.cache[cache_key] = processed
                    results.append(processed)

                self.processed_count += 1

            except Exception as e:
                self.error_count += 1
                errors.append({
                    "record_id": record.id,
                    "error": str(e),
                    "timestamp": datetime.now().isoformat()
                })

        # Aggregate results
        aggregated = self._aggregate_results(results) if results else {}

        return {
            "status": "completed",
            "processed": len(results),
            "errors": errors,
            "aggregated": aggregated
        }

    def _transform_record(self, record: DataRecord) -> Dict[str, Any]:
        """Apply transformations to a single record."""
        transformed = {
            "id": record.id,
            "original_value": record.value,
            "transformed_value": record.value
        }

        # Apply configured transformations
        for transform in self.config.get('transforms', []):
            if transform['type'] == 'scale':
                transformed['transformed_value'] *= transform['factor']
            elif transform['type'] == 'offset':
                transformed['transformed_value'] += transform['amount']
            elif transform['type'] == 'clamp':
                min_val = transform.get('min', float('-inf'))
                max_val = transform.get('max', float('inf'))
                transformed['transformed_value'] = max(min_val, min(max_val, transformed['transformed_value']))

        return transformed

    def _aggregate_results(self, results: List[Dict]) -> Dict[str, float]:
        """Aggregate processed results into summary statistics."""
        if not results:
            return {}

        values = [r['transformed_value'] for r in results]

        return {
            "count": len(values),
            "sum": sum(values),
            "mean": sum(values) / len(values),
            "min": min(values),
            "max": max(values)
        }

    def validate_and_clean(self, data: List[Dict]) -> List[DataRecord]:
        """
        Validate and clean raw input data, converting to DataRecord objects.
        Demonstrates complex validation logic.
        """
        cleaned = []

        for i, item in enumerate(data):
            # Required field validation
            if 'id' not in item:
                continue
            if 'value' not in item:
                continue

            # Type coercion with fallbacks
            try:
                value = float(item['value'])
            except (ValueError, TypeError):
                value = 0.0

            # Timestamp parsing
            if 'timestamp' in item:
                try:
                    ts = datetime.fromisoformat(item['timestamp'])
                except ValueError:
                    ts = datetime.now()
            else:
                ts = datetime.now()

            # Metadata sanitization
            metadata = {}
            if 'metadata' in item and isinstance(item['metadata'], dict):
                for key, val in item['metadata'].items():
                    if isinstance(val, (str, int, float, bool)):
                        metadata[key] = val
                    elif isinstance(val, list):
                        metadata[key] = [v for v in val if isinstance(v, (str, int, float))]

            cleaned.append(DataRecord(
                id=str(item['id']),
                value=value,
                timestamp=ts,
                metadata=metadata
            ))

        return cleaned

    def reset_counters(self):
        """Reset processing counters to zero."""
        self.processed_count = 0
        self.error_count = 0urn cleaned

class AsyncDataProcessor:
    """Handles asynchronous processing simulation."""
    def __init__(self, pipeline: DataPipeline):
        self.pipeline = pipeline
        self.callbacks = {
            'on_start': [],
            'on_complete': [],
            'on_error': []
        }
    
    def register_callback(self, event: str, callback: Any):
        if event in self.callbacks:
            self.callbacks[event].append(callback)
    
    async def process_async(self, records: List[DataRecord]):
        for callback in self.callbacks['on_start']:
            callback()
            
        try:
            result = self.pipeline.process_batch(records)
            for callback in self.callbacks['on_complete']:
                callback(result)
            return result
        except Exception as e:
            for callback in self.callbacks['on_error']:
                callback(e)
            raise

def create_sample_pipeline():
    config = {
        'enabled': True,
        'exchange_rates': {
            'EUR': 0.92,
            'JPY': 150.5,
            'GBP': 0.79
        },
        'transforms': [
            {'type': 'scale', 'factor': 1.05},
            {'type': 'offset', 'amount': 10.0}
        ]
    }
    return DataPipeline(config)

if __name__ == "__main__":
    pipeline = create_sample_pipeline()
    raw_data = [
        {'id': '101', 'value': 100, 'metadata': {'type': 'currency', 'currency': 'EUR'}},
        {'id': '102', 'value': -50, 'metadata': {'type': 'currency', 'currency': 'JPY'}},
        {'id': '103', 'value': 200, 'timestamp': '2024-01-01T12:00:00'}
    ]
    records = pipeline.validate_and_clean(raw_data)
    results = pipeline.process_batch(records)
    print(json.dumps(results, indent=2))
