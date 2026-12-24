"""A small synthetic skeleton for the tests: numbers only, no art."""


def skeleton():
    return {
        "skeleton": {"spine": "4.2.43"},
        "bones": [
            {"name": "root"},
            {"name": "arm", "parent": "root", "length": 100, "rotation": 30, "x": 10, "y": 20},
            {"name": "hand", "parent": "arm", "x": 100, "rotation": -15, "scaleX": 1.2, "shearY": 8},
            {"name": "tag", "parent": "hand", "x": 20, "y": 5, "inherit": "onlyTranslation"},
        ],
        "slots": [
            {"name": "glow", "bone": "root", "attachment": "glow", "color": "ffffff80"},
            {"name": "body", "bone": "arm", "attachment": "body"},
            {"name": "tag", "bone": "tag", "attachment": "tag"},
        ],
        "skins": [{"name": "default", "attachments": {
            "glow": {"glow": {"width": 200, "height": 200}},
            "tag": {"tag": {"x": 3, "y": -2, "rotation": 20, "scaleX": 1.5, "width": 30, "height": 10}},
            "body": {"body": {
                "type": "mesh", "width": 120, "height": 40, "hull": 6,
                "uvs": [0, 1, 0.5, 1, 1, 1, 1, 0, 0.5, 0, 0, 0],
                "triangles": [0, 1, 4, 0, 4, 5, 1, 2, 3, 1, 3, 4],
                # weighted: count, then bone, x, y, weight for each influence
                "vertices": [1, 1, 0, -20, 1, 2, 1, 60, -20, 0.5, 2, -40, -20, 0.5, 1, 2, 20, -20, 1,
                             1, 2, 20, 20, 1, 2, 1, 60, 20, 0.5, 2, -40, 20, 0.5, 1, 1, 0, 20, 1]}},
        }}],
        "animations": {"wave": {
            "slots": {"glow": {"rgba": [{"color": "ffffff80"}, {"time": 1, "color": "ff8040ff"}]}},
            "bones": {
                "arm": {"rotate": [{"curve": [0.2, 0, 0.3, 25]}, {"time": 0.5, "value": 25, "curve": [0.7, 25, 0.8, 0]}, {"time": 1}],
                        "translate": [{"curve": [0.2, 0, 0.3, 6, 0.1, 0, 0.4, -4]}, {"time": 0.5, "x": 6, "y": -4}, {"time": 1}]},
                "hand": {"scale": [{}, {"time": 0.5, "x": 1.1, "y": 0.9}, {"time": 1}], "shearx": [{}, {"time": 0.5, "value": 5}, {"time": 1}]},
            },
            "attachments": {"default": {"body": {"body": {"deform": [
                {}, {"time": 0.5, "offset": 2, "vertices": [3, -2, 3, -2], "curve": [0.6, 0, 0.8, 1]}, {"time": 1}]}}}},
            "drawOrder": [{"time": 0.3333, "offsets": [{"slot": "tag", "offset": -1}]}, {"time": 0.6667}],
        }},
    }


def limb():
    """One constraint of each kind, in a row: carry moves goal, reach follows goal, ride follows a path, sway swings the tail."""
    def bone(name, parent="root", x=0, y=0, **more):
        return {"name": name, "parent": parent, "x": x, "y": y, "length": 60, **more}
    parts = ("thigh", "shin", "foot", "car", "van", "tail", "hat")
    return {
        "skeleton": {"spine": "4.2.43"},
        "bones": [
            {"name": "root"}, bone("lead", x=80, y=-60), bone("goal", x=40, y=-90), bone("hip"), bone("hat", y=150),
            bone("thigh", "hip", rotation=-60), bone("shin", "thigh", 60, rotation=-40), bone("foot", "shin", 60, rotation=70),
            bone("rail", x=-200), bone("car"), bone("van", y=20), bone("tail", "hip", -20, rotation=180),
        ],
        "slots": [*({"name": name, "bone": name, "attachment": name} for name in parts), {"name": "rail", "bone": "rail", "attachment": "rail"}],
        "ik": [{"name": "reach", "order": 1, "bones": ["thigh", "shin"], "target": "goal", "bendPositive": False}],
        "transform": [{"name": "carry", "order": 0, "bones": ["goal"], "target": "lead", "rotation": 0,
                       "mixRotate": 0, "mixX": 0.5, "mixScaleX": 0, "mixShearY": 0}],
        "path": [{"name": "ride", "order": 2, "bones": ["car", "van"], "target": "rail", "position": 0.2, "spacing": 10}],
        "physics": [{"name": "sway", "order": 3, "bone": "tail", "rotate": 1, "inertia": 0.5, "strength": 60, "damping": 0.85}],
        "skins": [{"name": "default", "attachments": {
            **{name: {name: {"x": 20, "width": 40, "height": 10}} for name in parts},
            "rail": {"rail": {"type": "path", "vertexCount": 6, "lengths": [200, 400],
                              "vertices": [-50, 0, 0, 0, 50, 0, 100, 50, 200, 60, 260, 60]}}}}],
        "animations": {
            "move": {"bones": {"hip": {"translate": [{}, {"time": 0.5, "y": -15}, {"time": 1}]},
                               "hat": {"rotate": [{}, {"time": 0.5, "value": 20}, {"time": 1}]}}},
            "rest": {"bones": {"hat": {"rotate": [{}, {"time": 0.5, "value": 5}]}}},
        },
    }
