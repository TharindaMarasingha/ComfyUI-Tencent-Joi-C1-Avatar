from . import CATEGORY

PRESETS = {
    "Natural talking": "The speaker looks into the camera and talks naturally, blinking occasionally.",
    "Professional presenter": "The presenter speaks with upright posture and makes a small open-palm gesture.",
    "Friendly UGC creator": "The creator leans slightly toward the camera and speaks with a relaxed smile.",
    "Serious documentary": "The narrator holds a steady gaze and gives a slow, thoughtful nod.",
    "Podcast host": "The host speaks conversationally and tilts their head slightly for emphasis.",
    "Product explanation": "The presenter speaks clearly and gestures gently toward the product already in view.",
    "Gentle smile": "The speaker’s expression softens into a small smile as they talk.",
    "Emotional storytelling": "The storyteller raises their eyebrows slightly, then softens their expression.",
    "Confident speaker": "The speaker looks straight ahead and punctuates a phrase with one firm nod.",
    "Singing performance": "The singer follows the vocal phrasing with a gentle, rhythmic head sway.",
    "Minimal movement": "The subject speaks with a steady head and subtle natural blinks.",
    "Custom": "",
}


class JoiAvatarMotionPrompt:
    CATEGORY = CATEGORY
    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("motion_prompt",)
    FUNCTION = "compose"

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "preset": (list(PRESETS), {"tooltip": "Use one or two actions per five seconds."}),
                "instructions": (
                    "STRING",
                    {
                        "multiline": True,
                        "default": "",
                        "tooltip": "Append movement or expression details.",
                    },
                ),
                "override": (
                    "STRING",
                    {
                        "multiline": True,
                        "default": "",
                        "advanced": True,
                        "tooltip": "Replace the preset wording, or leave blank.",
                    },
                ),
            }
        }

    def compose(self, preset, instructions="", override=""):
        return ("\n".join(filter(None, [override.strip() or PRESETS[preset], instructions.strip()])),)
