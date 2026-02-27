# Changelog

All notable changes to **comfyui-grok-vision** are documented here.
This project follows [Semantic Versioning](https://semver.org/) and
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) conventions.

---

## [Unreleased]

### Planned
- Node `GrokTextRefineNode` per pipeline text-only (senza immagine)
- Supporto multi-immagine nello stesso messaggio
- Cache opzionale delle risposte API per risparmiare token

---

## [v1.0.0] — 2026-02-27

### Added
- **`GrokVisionPromptNode`** — invia un'immagine a Grok Vision API e
  restituisce un prompt testuale. Supporta `system_prompt` via input
  collegato o `custom_instruction` inline.
- **`GrokPromptManagerNode`** — carica e seleziona system prompt dalla
  sezione `qwenvl` di un file JSON. Dropdown auto-aggiornato tramite
  `IS_CHANGED` senza riavvio di ComfyUI.
- **`GrokTextStyleNode`** — carica stili testuali dalla sezione
  `qwen_text.styles` dello stesso JSON. Utile per pipeline
  text-to-text di raffinamento prompt.
- **`GrokSavePromptNode`** — salva nuovi system prompt nel file JSON
  in modo atomico (write-tmp + rename). Supporta sezioni `qwenvl` e
  `qwen_text`. Protezione da sovrascrittura accidentale con flag
  `overwrite`.
- **`GrokApiKeyLoaderNode`** — carica la API key xAI da un file di
  testo esterno per evitare di esporla nel workflow.
- File `example_prompts.json` con preset pronti all'uso.
- Workflow di esempio `workflows/grok_vision_to_prompt.json`.
- GitHub Actions: CI (lint ruff + pytest multi-version) e release
  automatica su tag semver.

[Unreleased]: https://github.com/YOUR_USERNAME/comfyui-grok-vision/compare/v1.0.0...HEAD
[v1.0.0]:     https://github.com/YOUR_USERNAME/comfyui-grok-vision/releases/tag/v1.0.0
