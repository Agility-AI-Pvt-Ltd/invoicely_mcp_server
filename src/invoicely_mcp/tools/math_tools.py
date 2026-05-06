"""Math helpers used by MCP tool wrappers."""


class MathTools:
    """Small deterministic math operations exposed through MCP."""

    @staticmethod
    def add(a: float, b: float) -> dict[str, float]:
        result = a + b
        return {"a": a, "b": b, "result": result}

    @staticmethod
    def multiply(x: float, y: float) -> dict[str, float]:
        result = x * y
        return {"x": x, "y": y, "result": result}
