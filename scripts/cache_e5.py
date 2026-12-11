"""Fetch the pinned optional E5 embedding snapshot once, with no account token."""
import os

from license_sahulat.dataset import ROOT
from license_sahulat.model_config import E5_NAME, E5_REVISION


def main():
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
    os.environ.setdefault("HF_HUB_DOWNLOAD_TIMEOUT", "25")
    from huggingface_hub import snapshot_download

    snapshot_download(
        E5_NAME, revision=E5_REVISION, token=False, max_workers=2,
        local_dir=ROOT / ".runtime" / "models" / "e5" / E5_REVISION,
        allow_patterns=[
            "config.json", "modules.json", "config_sentence_transformers.json",
            "sentence_bert_config.json", "1_Pooling/config.json",
            "model.safetensors", "tokenizer.json", "tokenizer_config.json",
            "special_tokens_map.json", "sentencepiece.bpe.model",
        ],
    )


if __name__ == "__main__":
    main()
