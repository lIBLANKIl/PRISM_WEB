"""transformers + PEFT 추론 엔진.

평가 때와 같은 방식으로 돌립니다: 베이스 모델(bf16)에 LoRA 어댑터를 얹고, 생각 모드를 끈 채 greedy로 생성합니다.
같은 베이스를 쓰는 어댑터끼리는 베이스를 한 번만 올리고 어댑터만 바꿔 끼웁니다.
베이스가 다른 모델을 고르면 기존 모델을 내리고 새로 올립니다(수십 초~수 분).
GPU는 한 번에 한 요청만 씁니다.
"""

import gc
import threading
from typing import Iterator

MAX_NEW_TOKENS = 1024


class Engine:
    def __init__(self, models: list[dict]):
        self.models = {m["id"]: m for m in models}
        self.lock = threading.Lock()
        self.state = {"status": "idle", "current": None, "error": None}
        self._base_path = None
        self._model = None
        self._tok = None
        self._peft = None
        self._adapters: set[str] = set()

    # ---------- 불러오기 ----------
    def _load_base(self, base_path: str):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        self._model = self._peft = self._tok = None
        self._adapters = set()
        gc.collect()
        if torch.cuda.is_available():  # ROCm torch도 "cuda" 이름을 씁니다
            torch.cuda.empty_cache()
        device = "cuda" if torch.cuda.is_available() else "cpu"
        self._tok = AutoTokenizer.from_pretrained(base_path)
        self._model = AutoModelForCausalLM.from_pretrained(base_path, torch_dtype=torch.bfloat16).to(device)
        self._model.eval()
        self._base_path = base_path

    def _activate(self, model_id: str):
        from peft import PeftModel

        m = self.models[model_id]
        if self._base_path != m["base"]:
            self._load_base(m["base"])
        if self._peft is None:
            self._peft = PeftModel.from_pretrained(self._model, m["adapter"], adapter_name=model_id)
            self._peft.eval()
        elif model_id not in self._adapters:
            self._peft.load_adapter(m["adapter"], adapter_name=model_id)
        self._adapters.add(model_id)
        self._peft.set_adapter(model_id)
        self.state.update(current=model_id)

    def load(self, model_id: str):
        """모델을 미리 올려 둡니다. 실패하면 state에 오류를 남깁니다."""
        with self.lock:
            if self.state["current"] == model_id and self.state["status"] == "ready":
                return
            self.state.update(status="loading", error=None)
            try:
                self._activate(model_id)
                self.state.update(status="ready")
            except Exception as e:  # noqa: BLE001 - 화면에 원인을 보여 주기 위함
                self.state.update(status="error", error=f"{type(e).__name__}: {e}")

    # ---------- 생성 ----------
    def generate(self, model_id: str, messages: list[dict]) -> Iterator[str]:
        import torch
        from transformers import TextIteratorStreamer

        with self.lock:
            if self.state["current"] != model_id or self.state["status"] != "ready":
                self.state.update(status="loading", error=None)
                try:
                    self._activate(model_id)
                    self.state.update(status="ready")
                except Exception as e:  # noqa: BLE001
                    self.state.update(status="error", error=f"{type(e).__name__}: {e}")
                    raise

            prompt = self._tok.apply_chat_template(
                messages, tokenize=False, add_generation_prompt=True, enable_thinking=False
            )
            inputs = self._tok(prompt, return_tensors="pt").to(self._peft.device)
            streamer = TextIteratorStreamer(self._tok, skip_prompt=True, skip_special_tokens=True)
            kwargs = dict(
                **inputs,
                streamer=streamer,
                max_new_tokens=MAX_NEW_TOKENS,
                do_sample=False,  # 평가와 같은 greedy
                pad_token_id=self._tok.pad_token_id or self._tok.eos_token_id,
            )
            errors: list[BaseException] = []

            def run():
                try:
                    with torch.inference_mode():
                        self._peft.generate(**kwargs)
                except BaseException as e:  # noqa: BLE001
                    errors.append(e)
                    streamer.end()

            t = threading.Thread(target=run, daemon=True)
            t.start()
            for piece in streamer:
                if piece:
                    yield piece
            t.join()
            if errors:
                raise errors[0]
