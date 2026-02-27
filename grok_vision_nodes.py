"""
ComfyUI Custom Node Pack: Grok Vision + System Prompt Manager
=============================================================

Nodi inclusi:
  1. GrokVisionPromptNode      — Invia immagine a Grok Vision API, usa system prompt dal JSON
  2. GrokPromptManagerNode     — Carica/seleziona system prompt dal file JSON (qwenvl)
  3. GrokTextStyleNode         — Carica stili testuali dal file JSON (qwen_text.styles)
  4. GrokSavePromptNode        — Salva un nuovo system prompt nel file JSON
  5. GrokApiKeyLoaderNode      — Carica API key da file di testo

Installazione:
  1. Copia questa cartella in: ComfyUI/custom_nodes/
  2. Riavvia ComfyUI
  3. I nodi appariranno nella categoria "Grok / Vision"

Struttura JSON attesa (AILab_System_Prompts.json):
  {
    "_preset_prompts": ["nome1", ...],
    "qwenvl": { "nome1": "system prompt testo...", ... },
    "qwen_text": {
      "styles": { "nome_stile": { "system_prompt": "..." }, ... }
    }
  }
"""

import base64
import json
import io
import os
import time
import numpy as np
from PIL import Image

try:
    import requests
except ImportError:
    raise ImportError("Il pacchetto 'requests' e' richiesto. Eseguire: pip install requests")


# ---------------------------------------------------------------------------
# Costanti
# ---------------------------------------------------------------------------
GROK_API_URL   = "https://api.x.ai/v1/chat/completions"
DEFAULT_MODEL  = "grok-2-vision-latest"
VISION_SECTION = "qwenvl"
TEXT_SECTION   = "qwen_text"


# ---------------------------------------------------------------------------
# Utility condivise
# ---------------------------------------------------------------------------
def _load_json(path: str) -> dict:
    """Carica il file JSON. Lo crea con struttura vuota se non esiste."""
    path = os.path.expanduser(path.strip())
    if not os.path.exists(path):
        default = {
            "_preset_prompts": [],
            VISION_SECTION: {},
            TEXT_SECTION: {"styles": {}}
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(default, f, ensure_ascii=False, indent=2)
        return default
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _save_json(path: str, data: dict) -> None:
    """Salva il dict come JSON (pretty-printed, UTF-8) in modo atomico."""
    path = os.path.expanduser(path.strip())
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def _tensor_to_base64(image_tensor, index: int = 0) -> str:
    """Converte un tensore ComfyUI (BHWC, float32, [0,1]) in PNG base64."""
    try:
        import torch
        if isinstance(image_tensor, torch.Tensor):
            image_tensor = image_tensor.cpu().numpy()
    except ImportError:
        pass

    if image_tensor.ndim == 4:
        idx = min(index, image_tensor.shape[0] - 1)
        img_np = image_tensor[idx]
    else:
        img_np = image_tensor

    img_np = np.clip(img_np * 255.0, 0, 255).astype(np.uint8)
    pil_image = Image.fromarray(img_np)
    buffer = io.BytesIO()
    pil_image.save(buffer, format="PNG", optimize=False)
    buffer.seek(0)
    return base64.b64encode(buffer.read()).decode("utf-8")


def _call_grok_api(
    api_key: str,
    model: str,
    system_prompt: str,
    user_message,
    max_tokens: int = 300,
    temperature: float = 0.7,
) -> str:
    """Chiamata generica all'API Grok. Restituisce il testo della risposta."""
    messages = []
    if system_prompt.strip():
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": user_message})

    payload = {
        "model": model,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "messages": messages,
    }
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key.strip()}",
    }

    try:
        response = requests.post(
            GROK_API_URL, headers=headers,
            data=json.dumps(payload), timeout=90
        )
        response.raise_for_status()
    except requests.exceptions.HTTPError as e:
        try:
            err = response.json()
        except Exception:
            err = response.text
        raise RuntimeError(f"Errore API Grok ({response.status_code}): {err}") from e
    except requests.exceptions.RequestException as e:
        raise RuntimeError(f"Errore di rete: {e}") from e

    data = response.json()
    try:
        return data["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError) as e:
        raise RuntimeError(f"Risposta API inattesa: {json.dumps(data, indent=2)}") from e


# ===========================================================================
# NODO 1 — Grok Vision Prompt
# ===========================================================================
class GrokVisionPromptNode:
    """
    Invia un'immagine a Grok Vision e restituisce un prompt testuale.
    Il system prompt puo' provenire da GrokPromptManagerNode (priorita')
    oppure dal campo custom_instruction.
    """

    CATEGORY = "Grok / Vision"
    FUNCTION = "generate_prompt"
    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("prompt",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image":   ("IMAGE",),
                "api_key": ("STRING", {
                    "default": "",
                    "multiline": False,
                    "placeholder": "xai-xxxxxxxxxxxxxxxxxxxxxxxx",
                }),
            },
            "optional": {
                "system_prompt": ("STRING", {
                    "forceInput": True,
                    "tooltip": "Collega GrokPromptManagerNode qui (ha priorita' su custom_instruction).",
                }),
                "custom_instruction": ("STRING", {
                    "default": (
                        "Describe this image in detail as a Stable Diffusion prompt. "
                        "Focus on subject, style, colors, lighting, and composition. "
                        "Return only the prompt text, no explanations."
                    ),
                    "multiline": True,
                }),
                "model":       ("STRING", {"default": DEFAULT_MODEL}),
                "max_tokens":  ("INT",   {"default": 300, "min": 50,  "max": 2048, "step": 10}),
                "temperature": ("FLOAT", {"default": 0.7, "min": 0.0, "max": 2.0,  "step": 0.05}),
                "image_index": ("INT",   {"default": 0,   "min": 0,   "max": 63,   "step": 1}),
            },
        }

    def generate_prompt(
        self, image, api_key: str,
        system_prompt: str = "",
        custom_instruction: str = "",
        model: str = DEFAULT_MODEL,
        max_tokens: int = 300,
        temperature: float = 0.7,
        image_index: int = 0,
    ):
        if not api_key.strip():
            raise ValueError("API key mancante.")

        instruction = system_prompt.strip() if system_prompt.strip() else custom_instruction.strip()
        if not instruction:
            raise ValueError("Nessun system prompt o custom_instruction fornito.")

        b64_image = _tensor_to_base64(image, image_index)

        user_content = [
            {
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/png;base64,{b64_image}",
                    "detail": "high",
                },
            },
            {"type": "text", "text": "Analyze the image and respond according to the system prompt."},
        ]

        result = _call_grok_api(
            api_key=api_key,
            model=model,
            system_prompt=instruction,
            user_message=user_content,
            max_tokens=max_tokens,
            temperature=temperature,
        )

        print(f"[GrokVisionPromptNode] Prompt generato:\n{result}\n")
        return (result,)


# ===========================================================================
# NODO 2 — Gestione system prompt vision (sezione qwenvl)
# ===========================================================================
class GrokPromptManagerNode:
    """
    Legge la sezione 'qwenvl' del JSON e permette di selezionare un prompt
    tramite dropdown. Il JSON viene riletto ad ogni esecuzione: puoi
    aggiungere prompt con GrokSavePromptNode senza riavviare ComfyUI.
    """

    CATEGORY = "Grok / Vision"
    FUNCTION = "load_prompt"
    RETURN_TYPES = ("STRING", "STRING")
    RETURN_NAMES = ("system_prompt", "prompt_name")

    @classmethod
    def _get_prompt_names(cls, json_path: str) -> list:
        try:
            data = _load_json(json_path)
            names = list(data.get(VISION_SECTION, {}).keys())
            return names if names else ["(sezione vuota)"]
        except Exception as e:
            return [f"Errore: {e}"]

    @classmethod
    def INPUT_TYPES(cls):
        default_path = "AILab_System_Prompts.json"
        names = cls._get_prompt_names(default_path)
        return {
            "required": {
                "json_path": ("STRING", {
                    "default": default_path,
                    "multiline": False,
                    "placeholder": "percorso/del/file.json",
                }),
                "prompt_name": (names, {}),
            },
        }

    def load_prompt(self, json_path: str, prompt_name: str):
        data = _load_json(json_path)
        vision_prompts = data.get(VISION_SECTION, {})

        if prompt_name not in vision_prompts:
            raise ValueError(
                f"Prompt '{prompt_name}' non trovato. "
                f"Disponibili: {list(vision_prompts.keys())}"
            )

        text = vision_prompts[prompt_name]
        print(f"[GrokPromptManagerNode] Caricato: '{prompt_name}'")
        return (text, prompt_name)

    @classmethod
    def IS_CHANGED(cls, json_path: str, **kwargs):
        try:
            return str(os.path.getmtime(os.path.expanduser(json_path)))
        except Exception:
            return str(time.time())


# ===========================================================================
# NODO 3 — Stili testuali (sezione qwen_text.styles)
# ===========================================================================
class GrokTextStyleNode:
    """
    Carica gli stili dalla sezione qwen_text.styles del JSON.
    Utile per pipeline text-to-text dove Grok raffina un prompt scritto
    dall'utente prima di passarlo al modello di diffusione.
    """

    CATEGORY = "Grok / Vision"
    FUNCTION = "load_style"
    RETURN_TYPES = ("STRING", "STRING")
    RETURN_NAMES = ("system_prompt", "style_name")

    @classmethod
    def _get_style_names(cls, json_path: str) -> list:
        try:
            data = _load_json(json_path)
            styles = data.get(TEXT_SECTION, {}).get("styles", {})
            names = list(styles.keys())
            return names if names else ["(nessuno stile trovato)"]
        except Exception as e:
            return [f"Errore: {e}"]

    @classmethod
    def INPUT_TYPES(cls):
        default_path = "AILab_System_Prompts.json"
        names = cls._get_style_names(default_path)
        return {
            "required": {
                "json_path":  ("STRING", {
                    "default": default_path,
                    "multiline": False,
                }),
                "style_name": (names, {}),
            },
        }

    def load_style(self, json_path: str, style_name: str):
        data = _load_json(json_path)
        styles = data.get(TEXT_SECTION, {}).get("styles", {})

        if style_name not in styles:
            raise ValueError(
                f"Stile '{style_name}' non trovato. "
                f"Disponibili: {list(styles.keys())}"
            )

        text = styles[style_name].get("system_prompt", "")
        print(f"[GrokTextStyleNode] Stile caricato: '{style_name}'")
        return (text, style_name)

    @classmethod
    def IS_CHANGED(cls, json_path: str, **kwargs):
        try:
            return str(os.path.getmtime(os.path.expanduser(json_path)))
        except Exception:
            return str(time.time())


# ===========================================================================
# NODO 4 — Salva nuovo system prompt nel JSON
# ===========================================================================
class GrokSavePromptNode:
    """
    Salva (o sovrascrive) un system prompt nel file JSON.

    Sezione 'qwenvl':
      Aggiunge il prompt in data["qwenvl"][prompt_name] e lo registra
      in data["_preset_prompts"] se il nome e' nuovo.

    Sezione 'qwen_text':
      Aggiunge lo stile in data["qwen_text"]["styles"][prompt_name]["system_prompt"].

    Il campo 'overwrite' (default False) protegge da sovrascritture accidentali.
    """

    CATEGORY = "Grok / Vision"
    FUNCTION = "save_prompt"
    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("status",)
    OUTPUT_NODE = True

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "json_path": ("STRING", {
                    "default": "AILab_System_Prompts.json",
                    "multiline": False,
                }),
                "prompt_name": ("STRING", {
                    "default": "Nuovo Prompt",
                    "multiline": False,
                    "placeholder": "Nome del prompt (con emoji opzionale)",
                }),
                "prompt_text": ("STRING", {
                    "default": "",
                    "multiline": True,
                    "placeholder": "Testo del system prompt...",
                }),
                "section":   (["qwenvl", "qwen_text"], {}),
                "overwrite": ("BOOLEAN", {"default": False}),
            },
        }

    def save_prompt(
        self,
        json_path: str,
        prompt_name: str,
        prompt_text: str,
        section: str = "qwenvl",
        overwrite: bool = False,
    ):
        if not prompt_name.strip():
            raise ValueError("Il nome del prompt non puo' essere vuoto.")
        if not prompt_text.strip():
            raise ValueError("Il testo del prompt non puo' essere vuoto.")

        data = _load_json(json_path)
        name = prompt_name.strip()

        if section == "qwenvl":
            target = data.setdefault(VISION_SECTION, {})
            if name in target and not overwrite:
                raise ValueError(
                    f"Il prompt '{name}' esiste gia' in qwenvl. "
                    "Abilita 'overwrite' per sovrascriverlo."
                )
            target[name] = prompt_text.strip()
            preset_list = data.setdefault("_preset_prompts", [])
            if name not in preset_list:
                preset_list.append(name)
            status_msg = f"Salvato '{name}' in qwenvl"

        elif section == "qwen_text":
            styles = data.setdefault(TEXT_SECTION, {}).setdefault("styles", {})
            if name in styles and not overwrite:
                raise ValueError(
                    f"Lo stile '{name}' esiste gia' in qwen_text.styles. "
                    "Abilita 'overwrite' per sovrascriverlo."
                )
            styles[name] = {"system_prompt": prompt_text.strip()}
            status_msg = f"Salvato '{name}' in qwen_text.styles"

        else:
            raise ValueError(f"Sezione sconosciuta: {section}")

        _save_json(json_path, data)
        print(f"[GrokSavePromptNode] {status_msg}")
        return (status_msg,)


# ===========================================================================
# NODO 5 — API Key Loader
# ===========================================================================
class GrokApiKeyLoaderNode:
    """Carica la API key xAI da un file di testo esterno."""

    CATEGORY = "Grok / Vision"
    FUNCTION = "load_key"
    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("api_key",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "file_path": ("STRING", {
                    "default": "grok_api_key.txt",
                    "placeholder": "/percorso/assoluto/o/relativo/api_key.txt",
                }),
            }
        }

    def load_key(self, file_path: str):
        path = os.path.expanduser(file_path.strip())
        try:
            with open(path, "r", encoding="utf-8") as f:
                key = f.read().strip()
            if not key:
                raise ValueError("Il file e' vuoto.")
            return (key,)
        except FileNotFoundError:
            raise FileNotFoundError(
                f"File non trovato: {path}. "
                "Crea il file e incollaci la tua API key xAI."
            )


# ===========================================================================
# Registrazione nodi ComfyUI
# ===========================================================================
NODE_CLASS_MAPPINGS = {
    "GrokVisionPromptNode":  GrokVisionPromptNode,
    "GrokPromptManagerNode": GrokPromptManagerNode,
    "GrokTextStyleNode":     GrokTextStyleNode,
    "GrokSavePromptNode":    GrokSavePromptNode,
    "GrokApiKeyLoaderNode":  GrokApiKeyLoaderNode,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "GrokVisionPromptNode":  "Grok Vision → Prompt",
    "GrokPromptManagerNode": "Grok Prompt Manager (Vision)",
    "GrokTextStyleNode":     "Grok Text Style Loader",
    "GrokSavePromptNode":    "Grok Save Prompt",
    "GrokApiKeyLoaderNode":  "Grok API Key Loader",
}
