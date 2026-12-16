"""Deterministic self-test using only artificial samples in a private database."""


def check_installation():
    from . import Corrector, __version__, review_english

    checks = []

    def require(condition, name):
        if not condition:
            raise RuntimeError("Installation check failed: " + name)
        checks.append(name)

    with Corrector("self-test") as model:
        answer = model.correct("HOM", context="火腿")
        require((answer.raw, answer.text, answer.status) == ("HOM", "HAM", "suggestion"), "context")
        require(model.correct("HOM", protected=True).status == "protected", "protected")
        key = model.learn("MISQ", "MISO", cues=["soybean"], source="user")
        require(model.correct("MISQ", context="soybean").text == "MISO", "feedback")
        model.retract(key)
        require(model.inspect()["confirmed"] == 0, "retract")
    require("argument" in review_english("The optional arqument is missing.").text, "english")
    return {"ok": True, "version": __version__, "checks": checks, "storage": "memory"}
