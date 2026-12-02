from collections.abc import Mapping

from ..exceptions import StructuredOutputValidationError


class BuiltinJSONSchemaValidator:
    """Dependency-free validator for Purple Idiot's documented JSON Schema subset."""

    _KEYWORDS = {
        "type", "properties", "required", "additionalProperties", "items",
        "enum", "const", "minLength", "maxLength", "minimum", "maximum",
        "minItems", "maxItems", "minProperties", "maxProperties",
    }
    _TYPES = {"object", "array", "string", "integer", "number", "boolean", "null"}

    def validate_schema(self, schema):
        if not isinstance(schema, Mapping):
            raise StructuredOutputValidationError("schema must be a JSON object")
        self._validate_schema_node(schema, "$")

    def _validate_schema_node(self, schema, path):
        unknown = set(schema) - self._KEYWORDS
        if unknown:
            raise StructuredOutputValidationError(
                "{} contains unsupported schema keyword(s): {}".format(
                    path, ", ".join(sorted(unknown))
                )
            )
        schema_type = schema.get("type")
        if schema_type is not None and (
            not isinstance(schema_type, str) or schema_type not in self._TYPES
        ):
            raise StructuredOutputValidationError(
                "{} has unsupported schema type {!r}".format(path, schema_type)
            )
        if "properties" in schema:
            properties = schema["properties"]
            if not isinstance(properties, Mapping):
                raise StructuredOutputValidationError(path + ".properties must be an object")
            for name, child in properties.items():
                if not isinstance(name, str) or not isinstance(child, Mapping):
                    raise StructuredOutputValidationError(
                        path + ".properties must map names to schema objects"
                    )
                self._validate_schema_node(child, path + ".properties." + name)
        if "required" in schema:
            required = schema["required"]
            if (
                not isinstance(required, (list, tuple))
                or any(not isinstance(item, str) for item in required)
                or len(set(required)) != len(required)
            ):
                raise StructuredOutputValidationError(
                    path + ".required must be an array of unique strings"
                )
        if "additionalProperties" in schema and not isinstance(
            schema["additionalProperties"], bool
        ):
            raise StructuredOutputValidationError(
                path + ".additionalProperties must be a boolean"
            )
        if "items" in schema:
            if not isinstance(schema["items"], Mapping):
                raise StructuredOutputValidationError(path + ".items must be a schema object")
            self._validate_schema_node(schema["items"], path + ".items")
        for keyword in (
            "minLength", "maxLength", "minItems", "maxItems",
            "minProperties", "maxProperties",
        ):
            if keyword in schema and (
                isinstance(schema[keyword], bool)
                or not isinstance(schema[keyword], int)
                or schema[keyword] < 0
            ):
                raise StructuredOutputValidationError(
                    "{}.{} must be a non-negative integer".format(path, keyword)
                )
        for keyword in ("minimum", "maximum"):
            if keyword in schema and (
                isinstance(schema[keyword], bool)
                or not isinstance(schema[keyword], (int, float))
            ):
                raise StructuredOutputValidationError(
                    "{}.{} must be a number".format(path, keyword)
                )
        if "enum" in schema and (
            not isinstance(schema["enum"], (list, tuple)) or not schema["enum"]
        ):
            raise StructuredOutputValidationError(path + ".enum must be a non-empty array")
        for lower, upper in (
            ("minLength", "maxLength"),
            ("minItems", "maxItems"),
            ("minProperties", "maxProperties"),
            ("minimum", "maximum"),
        ):
            if lower in schema and upper in schema and schema[lower] > schema[upper]:
                raise StructuredOutputValidationError(
                    "{}.{} cannot exceed {}".format(path, lower, upper)
                )

    def validate(self, value, schema):
        self.validate_schema(schema)
        self._validate_value(value, schema, "$")

    def _validate_value(self, value, schema, path):
        expected = schema.get("type")
        if expected is not None and not self._matches_type(value, expected):
            raise StructuredOutputValidationError(
                "{} must be of type {}".format(path, expected)
            )
        if "enum" in schema and not any(self._json_equal(value, item) for item in schema["enum"]):
            raise StructuredOutputValidationError(path + " is not one of the allowed enum values")
        if "const" in schema and not self._json_equal(value, schema["const"]):
            raise StructuredOutputValidationError(path + " does not match the required constant")
        if isinstance(value, str):
            if "minLength" in schema and len(value) < schema["minLength"]:
                raise StructuredOutputValidationError(path + " is shorter than minLength")
            if "maxLength" in schema and len(value) > schema["maxLength"]:
                raise StructuredOutputValidationError(path + " is longer than maxLength")
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            if "minimum" in schema and value < schema["minimum"]:
                raise StructuredOutputValidationError(path + " is below minimum")
            if "maximum" in schema and value > schema["maximum"]:
                raise StructuredOutputValidationError(path + " is above maximum")
        if isinstance(value, (list, tuple)):
            if "minItems" in schema and len(value) < schema["minItems"]:
                raise StructuredOutputValidationError(path + " has fewer than minItems")
            if "maxItems" in schema and len(value) > schema["maxItems"]:
                raise StructuredOutputValidationError(path + " has more than maxItems")
            item_schema = schema.get("items")
            if item_schema is not None:
                for index, item in enumerate(value):
                    self._validate_value(item, item_schema, "{}[{}]".format(path, index))
        if isinstance(value, Mapping):
            if "minProperties" in schema and len(value) < schema["minProperties"]:
                raise StructuredOutputValidationError(path + " has fewer than minProperties")
            if "maxProperties" in schema and len(value) > schema["maxProperties"]:
                raise StructuredOutputValidationError(path + " has more than maxProperties")
            properties = schema.get("properties", {})
            missing = [key for key in schema.get("required", ()) if key not in value]
            if missing:
                raise StructuredOutputValidationError(
                    "{} is missing required property/properties: {}".format(
                        path, ", ".join(missing)
                    )
                )
            if schema.get("additionalProperties") is False:
                extra = set(value) - set(properties)
                if extra:
                    raise StructuredOutputValidationError(
                        "{} contains additional property/properties: {}".format(
                            path, ", ".join(sorted(extra))
                        )
                    )
            for key, item in value.items():
                if key in properties:
                    self._validate_value(item, properties[key], path + "." + key)

    @staticmethod
    def _matches_type(value, expected):
        if expected == "object":
            return isinstance(value, Mapping)
        if expected == "array":
            return isinstance(value, (list, tuple))
        if expected == "string":
            return isinstance(value, str)
        if expected == "integer":
            return isinstance(value, int) and not isinstance(value, bool)
        if expected == "number":
            return isinstance(value, (int, float)) and not isinstance(value, bool)
        if expected == "boolean":
            return isinstance(value, bool)
        if expected == "null":
            return value is None
        return False

    @classmethod
    def _json_equal(cls, left, right):
        if isinstance(left, bool) or isinstance(right, bool):
            return type(left) is type(right) and left == right
        if isinstance(left, Mapping) and isinstance(right, Mapping):
            return (
                set(left) == set(right)
                and all(cls._json_equal(left[key], right[key]) for key in left)
            )
        if isinstance(left, (list, tuple)) and isinstance(right, (list, tuple)):
            return len(left) == len(right) and all(
                cls._json_equal(a, b) for a, b in zip(left, right)
            )
        if isinstance(left, (int, float)) and isinstance(right, (int, float)):
            return left == right
        return type(left) is type(right) and left == right
