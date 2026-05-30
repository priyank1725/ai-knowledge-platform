from collections.abc import Mapping, Sequence
from typing import Any


class RuleEvaluator:
    supported_operators = {
        "equals",
        "contains",
        "greater_than",
        "less_than",
        "in",
    }

    def evaluate(self, conditions: Mapping[str, Any], document: Mapping[str, Any]) -> bool:
        field = conditions.get("field")
        operator = conditions.get("operator")
        expected_value = conditions.get("value")

        if not isinstance(field, str) or operator not in self.supported_operators:
            return False

        actual_value = document.get(field)

        if operator == "equals":
            return actual_value == expected_value

        if operator == "contains":
            return self._contains(actual_value, expected_value)

        if operator == "greater_than":
            return self._compare(actual_value, expected_value, "greater_than")

        if operator == "less_than":
            return self._compare(actual_value, expected_value, "less_than")

        if operator == "in":
            return self._in(actual_value, expected_value)

        return False

    def _contains(self, actual_value: Any, expected_value: Any) -> bool:
        if actual_value is None:
            return False

        if isinstance(actual_value, str):
            return str(expected_value).lower() in actual_value.lower()

        if isinstance(actual_value, Sequence) and not isinstance(actual_value, str):
            return expected_value in actual_value

        return str(expected_value).lower() in str(actual_value).lower()

    def _compare(self, actual_value: Any, expected_value: Any, operator: str) -> bool:
        try:
            actual_number = float(actual_value)
            expected_number = float(expected_value)
        except (TypeError, ValueError):
            return False

        if operator == "greater_than":
            return actual_number > expected_number

        return actual_number < expected_number

    def _in(self, actual_value: Any, expected_value: Any) -> bool:
        if isinstance(expected_value, Sequence) and not isinstance(expected_value, str):
            return actual_value in expected_value

        return False
