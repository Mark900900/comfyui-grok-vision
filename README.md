# comfyui-grok-vision

> **ComfyUI custom nodes** to send images to the **xAI Grok Vision API** and generate text prompts — with a full system-prompt manager backed by a JSON file.

[![CI](https://github.com/YOUR_USERNAME/comfyui-grok-vision/actions/workflows/ci.yml/badge.svg)](https://github.com/YOUR_USERNAME/comfyui-grok-vision/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)

---

## ✨ Features

- **Image → Prompt** — send any ComfyUI image tensor to Grok Vision and receive a descriptive text prompt ready for diffusion models.
- **Prompt Manager** — load and switch between system prompts stored in a JSON file via dropdown, no ComfyUI restart needed.
- **Text Style Loader** — pick from `qwen_text` styles (Enhance, Refine, Creative Rewrite…) for text-to-text prompt refinement pipelines.
- **Save Prompt** — write new system prompts into the JSON directly from within a workflow. Atomic writes protect against file corruption.
- **API Key Loader** — load your xAI key from an external file so it never appears in workflow exports.

---

## 🗂️ Node Reference

| Node | Category | Inputs | Outputs |
|------|----------|--------|---------|
| `Grok Vision → Prompt` | Grok / Vision | image, api_key, system_prompt*, custom_instruction*, model, max_tokens, temperature, image_index | prompt (STRING) |
| `Grok Prompt Manager (Vision)` | Grok / Vision | json_path, prompt_name | system_prompt (STRING), prompt_name (STRING) |
| `Grok Text Style Loader` | Grok / Vision | json_path, style_name | system_prompt (STRING), style_name (STRING) |
| `Grok Save Prompt` | Grok / Vision | json_path, prompt_name, prompt_text, section, overwrite | status (STRING) |
| `Grok API Key Loader` | Grok / Vision | file_path | api_key (STRING) |

\* optional inputs

---

## ⚙️ Installation

### Option A — ComfyUI Manager (recommended)
Search for **comfyui-grok-vision** in the [ComfyUI Manager](https://github.com/ltdrdata/ComfyUI-Manager) and click **Install**.

### Option B — Manual
```bash
cd ComfyUI/custom_nodes
git clone https://github.com/YOUR_USERNAME/comfyui-grok-vision.git
pip install -r requirements.txt   # or: pip install requests Pillow numpy
```
Then **restart ComfyUI**.

### Requirements
- Python ≥ 3.10
- `requests >= 2.28`
- `Pillow >= 9.0`
- `numpy >= 1.24`
- An **xAI API key** — get one at [console.x.ai](https://console.x.ai)

---

## 🚀 Quick Start

### 1. Store your API key
Create a plain text file (never commit this!):
```
ComfyUI/
└── grok_api_key.txt   ← paste your xai-xxx key here
```

### 2. Prepare your prompts JSON
Copy `example_prompts.json` to your ComfyUI root and rename it (or use it as-is):
```bash
cp custom_nodes/comfyui-grok-vision/example_prompts.json AILab_System_Prompts.json
```

### 3. Load the example workflow
Open **ComfyUI → Load** and select:
```
custom_nodes/comfyui-grok-vision/workflows/grok_vision_to_prompt.json
```

---

## 🔧 Typical Workflows

### Vision Pipeline (image → prompt → diffusion)
```
[Load Image] ──────────────────────────────────┐
[Grok API Key Loader] ─────────────────────────┤
[Grok Prompt Manager] ─────────────────────────┴─▶ [Grok Vision → Prompt]
                                                          │
                                                          ▼
                                               [CLIP Text Encode]
                                                          │
                                                          ▼
                                                    [KSampler] ──▶ [Save Image]
```

### Text Refinement Pipeline (raw text → refined prompt)
```
[Text Input (raw idea)] ─────────────────────┐
[Grok Text Style Loader] ────────────────────┴─▶ [Grok Vision → Prompt]
                                                        │ (no image input)
                                                        ▼
                                              [CLIP Text Encode]
```

### Add a New Prompt Without Leaving ComfyUI
```
[Grok Save Prompt]  ←  type name + text + select section
       │
       ▼
  JSON updated ──▶ [Grok Prompt Manager] picks it up on next run
```

---

## 📄 JSON Format

The nodes read from (and write to) a single JSON file with this structure:

```json
{
  "_preset_prompts": ["🖼️ Tags", "🎬 Cinematic Description"],
  "qwenvl": {
    "🖼️ Tags": "Generate comma-separated visual tags only...",
    "🎬 Cinematic Description": "Describe this scene like a film still..."
  },
  "qwen_text": {
    "styles": {
      "📝 Enhance": {
        "system_prompt": "You are a professional photography prompt writer..."
      },
      "📝 Refine": {
        "system_prompt": "You are a photography prompt refiner..."
      }
    }
  }
}
```

- **`qwenvl`** — vision system prompts, used by `Grok Prompt Manager`.
- **`qwen_text.styles`** — text style prompts, used by `Grok Text Style Loader`.
- **`_preset_prompts`** — ordered list of names for UI hints; auto-updated by `Grok Save Prompt`.

A ready-to-use starting file is provided: [`example_prompts.json`](example_prompts.json).

---

## 🔑 API Key Security

**Never commit your API key to version control.**

- `.gitignore` already excludes `grok_api_key.txt` and `.env` files.
- Use `Grok API Key Loader` to load the key from a file outside the repo.
- Alternatively, set the key as an environment variable and read it in a custom Python node.

---

## 🤝 Contributing

Contributions are welcome!

1. Fork the repository
2. Create a feature branch: `git checkout -b feat/my-feature`
3. Commit with conventional commits: `git commit -m "feat: add XYZ"`
4. Push and open a Pull Request against `main`

Please run `ruff check .` before submitting. The CI will enforce it.

---

## 📋 Roadmap

- [ ] `GrokTextRefineNode` — standalone text-only node (no image input required)
- [ ] Multi-image support in a single API call
- [ ] Optional response caching to reduce API token usage
- [ ] ComfyUI Manager registry submission

---

## 📜 License

[MIT](LICENSE) — © 2026 comfyui-grok-vision contributors.

> This project is not affiliated with xAI or Anthropic.
> Grok is a trademark of xAI.
