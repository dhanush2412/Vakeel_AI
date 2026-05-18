from huggingface_hub import snapshot_download

print("Downloading HuggingFaceTB/SmolLM2-135M-Instruct (~270MB)...")
path = snapshot_download("HuggingFaceTB/SmolLM2-135M-Instruct")
print("Done! Saved to:", path)
print("\nNow edit config.yaml: change  backend: extractive  to  backend: huggingface")
