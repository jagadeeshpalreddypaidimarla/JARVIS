"""Explicit opt-in download of the speech model. No remote model code."""
import os
from jarvis.voice import ACCURACY,BASE
import sys
name="small" if "--small" in sys.argv else "base"
MODEL=BASE/"Speech"/name

def main():
    os.environ["HF_HUB_DISABLE_TELEMETRY"]="1"
    from faster_whisper.utils import download_model
    from faster_whisper import WhisperModel
    MODEL.mkdir(parents=True,exist_ok=True)
    print("Checking multilingual Whisper",name,"from Hugging Face.")
    if all((MODEL/name).is_file() for name in ("model.bin","tokenizer.json","config.json")):
        try:
            WhisperModel(str(MODEL),device="cpu",compute_type="int8",local_files_only=True)
            print("The existing speech model loaded. No new download was needed.")
            return
        except Exception:
            print("Existing model incomplete. Checking download.")
    download_model(name,output_dir=str(MODEL))
    for name in ("model.bin","tokenizer.json","config.json"):
        if not (MODEL/name).is_file():
            raise SystemExit("Model incomplete. Retry Setup-Voice.cmd.")
    os.environ["HF_HUB_OFFLINE"]="1"
    WhisperModel(str(MODEL),device="cpu",compute_type="int8",local_files_only=True)
    print("The speech model loaded locally. Return to JARVIS. Click Resume listening if stopped.")
if __name__=="__main__":
    main()
    if name=="small":
        ACCURACY.touch()
    else:
        ACCURACY.unlink(missing_ok=True)
    print("Selected Whisper",name,"for the next launch.")
