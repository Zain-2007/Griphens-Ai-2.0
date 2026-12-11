GTE_NAME = "Alibaba-NLP/gte-Qwen2-1.5B-instruct"
GTE_REVISION = "a9af15a6372d7d6b25e9fb07c2ccb9e1fe645644"
GTE_CODE = {
    "modeling_qwen.py": "99ba535c53fb52c61067ddbc7f70e0b877ec3a2aa53bd89a559432a3efc7f0a7",
    "tokenization_qwen.py": "e15b8ea81d39b3dda3acf751b4a00a7dabbf9f687e026608c06b3849925e3169",
    "config.json": "6be8440493f63c39e989842d4747127a71b1d680839af44dc105245e06a333d1",
    "tokenizer_config.json": "d1b4928d0e7e7c1881a23eb235f6081d6d9db3d67f6ce5272f571feaf12fd944",
    "config_sentence_transformers.json": "89df38eb06c9f934ee613d846fd9ea88468cc99791e036b5bbc412411fbb1c95",
    "modules.json": "84e40c8e006c9b1d6c122e02cba9b02458120b5fb0c87b746c41e0207cf642cf",
}
E5_NAME = "intfloat/multilingual-e5-small"
E5_REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
MODELS = {"gte": (GTE_NAME, GTE_REVISION, 1536), "e5": (E5_NAME, E5_REVISION, 384)}
MAX_BATCH = 4
MAX_ITEM = 13_000
