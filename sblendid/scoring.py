import math
import statistics

RUBRIC = {
    "form": {
        "question": "How far are the main volumes shaped beyond simple blocks?",
        "anchors": {1: "one block or a few untouched primitives", 3: "a few blocks, roughly the right proportions",
                    5: "every main volume present with real proportions, frames and thicknesses",
                    7: "volumes shaped with intent: tilts, recesses, rounded corners where the product has them",
                    9: "every volume shaped like the real product, nothing left blocky"},
    },
    "secondary": {
        "question": "How much of the construction is modelled (panels, openings, frames, moving parts)?",
        "anchors": {1: "nothing: construction only implied by colour", 3: "main openings painted or barely recessed",
                    5: "main openings and moving parts modelled with their pivots",
                    7: "frames, reveals, handles and the inside of openings modelled",
                    9: "full construction including inner parts a player can reach"},
    },
    "fine": {
        "question": "How many small functional parts are modelled (controls, grilles, racks, hinges, screws)?",
        "anchors": {1: "none", 3: "one or two key controls", 5: "the controls a player uses",
                    7: "most functional small parts, inside and out", 9: "every small part including hidden ones"},
    },
    "surface": {
        "question": "How refined is the surface (edges, materials, printed graphics)?",
        "anchors": {1: "flat colour, hard 90 degree edges", 3: "a few flat colours, few bevels",
                    5: "separate materials per surface type, bevels on main edges",
                    7: "bevels on every hard edge, metal/glass/plastic read correctly, printed graphics",
                    9: "photoreal materials, wear, micro bevels, textures everywhere"},
    },
}

GUIDE = [
    "Score like a player of this game, not like a modeller in Blender: start from the 'game' shot (the player's camera), then use the close-ups.",
    "Score what a player perceives. Geometry a player never sees does not raise the score.",
    "Never score by triangle count or file size; use the metrics only as supporting evidence.",
    "Compare side by side with the reference images: an asset that would look out of place next to them is off target even if it is good.",
    "Each part is 1-10; the headline is their mean rounded to 0.5. Write one sentence per part saying why.",
    "The user's wishes win: if the user asked for more or less detail than the target, follow the user and say so.",
]


def half_steps(value):
    return math.floor(float(value) * 2 + 0.5) / 2


def headline(parts):
    missing = [k for k in RUBRIC if k not in parts]
    if missing:
        raise ValueError("missing score parts: %s" % ", ".join(missing))
    for key, value in parts.items():
        if key not in RUBRIC:
            raise ValueError("unknown score part %r (parts: %s)" % (key, ", ".join(RUBRIC)))
        if not 1 <= float(value) <= 10:
            raise ValueError("score parts are 1-10, got %s=%s" % (key, value))
    mean = sum(float(parts[k]) for k in RUBRIC) / len(RUBRIC)
    return half_steps(mean)


def target(project, asset):
    detail = asset.data["detail"]
    if detail.get("target") is not None and detail.get("target_by") == "user":
        return {"value": detail["target"], "source": "user", "reason": detail.get("target_reason")}
    refs = project.data.get("references", [])
    user_refs = [r for r in refs if r.get("scorer") == "user"]
    pool = user_refs or refs
    if pool:
        value = half_steps(statistics.median(r["score"]["headline"] for r in pool))
        return {"value": value, "source": "user references" if user_refs else "ai references",
                "references": [r["name"] for r in pool]}
    if detail.get("target") is not None:
        return {"value": detail["target"], "source": detail.get("target_by") or "ai", "reason": detail.get("target_reason")}
    return {"value": None, "source": None}


def verdict(score, goal, tolerance):
    if goal is None:
        return {"status": "no target", "message": "no detail target set yet"}
    delta = score - goal
    if abs(delta) <= tolerance:
        return {"status": "on target", "delta": delta}
    return {"status": "too detailed" if delta > 0 else "too plain", "delta": delta,
            "message": "headline %.1f vs target %.1f; show the user and follow their call" % (score, goal)}


def sheet():
    return {"parts": {k: {"question": v["question"], "anchors": v["anchors"]} for k, v in RUBRIC.items()}, "guide": GUIDE}
