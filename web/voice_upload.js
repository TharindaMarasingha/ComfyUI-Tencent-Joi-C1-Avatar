import { app } from "../../scripts/app.js";

// ComfyUI adds its audio player to built-in nodes by name only. The upload button looks the
// player up while it is being created, so audioUI has to come before upload.
app.registerExtension({
  name: "TencentJoiC1Avatar.VoiceUpload",
  beforeRegisterNodeDef(nodeType, nodeData) {
    if (nodeData.name !== "JoiAvatarVoiceUpload") return;
    const required = nodeData.input.required;
    const upload = required.upload;
    delete required.upload;
    required.audioUI = ["AUDIO_UI", {}];
    if (upload) required.upload = upload;
  },
});
