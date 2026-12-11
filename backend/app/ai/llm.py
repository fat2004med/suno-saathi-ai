"""Language-model provider adapters.

* OpenAICompatibleLLM works with any OpenAI-style /chat/completions endpoint:
  Groq (free tier), OpenRouter (free models), Google Gemini's OpenAI-compatible
  endpoint, OpenAI, a self-hosted Ollama / llama.cpp / vLLM server, etc.
* RuleBasedLLM needs no network or key. It is the offline/test fallback and
  answers simple things honestly; it says when a question needs online AI.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

import httpx

from app.core.config import Settings, get_settings
from app.core.errors import ProviderError, ProviderNotConfigured


@dataclass
class ChatMessage:
    role: str  # system | user | assistant
    content: str


@dataclass
class LLMResult:
    text: str
    provider: str
    model: str


class LLMProvider(ABC):
    name = "base"

    def __init__(self, settings: Settings):
        self.s = settings

    def is_configured(self) -> tuple[bool, str]:
        return True, "ready"

    @abstractmethod
    async def generate(self, messages: list[ChatMessage], *, language: str, emotion: str | None = None,
                       mode: str = "assistant", temperature: float = 0.7) -> LLMResult: ...


class OpenAICompatibleLLM(LLMProvider):
    name = "openai_compatible"

    def is_configured(self):
        if not self.s.llm_base_url:
            return False, "LLM_BASE_URL is not set."
        local = any(h in self.s.llm_base_url for h in ("localhost", "127.0.0.1", "0.0.0.0", "host.docker.internal"))
        if not self.s.llm_api_key and not local:
            return False, "LLM_API_KEY is not set (get a free key at console.groq.com or openrouter.ai)."
        return True, f"{self.s.llm_model} via {self.s.llm_base_url}"

    async def generate(self, messages, *, language, emotion=None, mode="assistant", temperature=0.7):
        ok, msg = self.is_configured()
        if not ok:
            raise ProviderNotConfigured(self.name, msg)
        headers = {"Content-Type": "application/json"}
        if self.s.llm_api_key:
            headers["Authorization"] = f"Bearer {self.s.llm_api_key}"
        body = {
            "model": self.s.llm_model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": temperature,
            "max_tokens": self.s.llm_max_tokens,
        }
        if "gpt-oss" in self.s.llm_model:
            # reasoning models: keep thinking short so the reply fits the token budget
            body["reasoning_effort"] = "low"
        url = self.s.llm_base_url.rstrip("/") + "/chat/completions"
        try:
            async with httpx.AsyncClient(timeout=self.s.llm_timeout_seconds) as c:
                r = await c.post(url, headers=headers, json=body)
        except httpx.TimeoutException as e:
            raise ProviderError(self.name, "The AI service took too long to respond.") from e
        except httpx.HTTPError as e:
            raise ProviderError(self.name, "Could not reach the AI service. Check the internet connection.") from e
        if r.status_code == 401:
            raise ProviderError(self.name, "The AI service rejected the API key. Check LLM_API_KEY.", retryable=False)
        if r.status_code == 429:
            raise ProviderError(self.name, "The free AI quota is temporarily used up (rate limit). Please try again shortly.")
        if r.status_code == 404 or (r.status_code == 400 and "model" in r.text.lower()):
            raise ProviderError(self.name, f"The AI model '{self.s.llm_model}' is not available at this provider. Set LLM_MODEL in backend/.env to a current model.", retryable=False)
        if r.status_code >= 400:
            raise ProviderError(self.name, f"AI service error ({r.status_code}).")
        try:
            data = r.json()
            text = (data["choices"][0]["message"]["content"] or "").strip()
        except (ValueError, KeyError, IndexError) as e:
            raise ProviderError(self.name, "The AI service returned an unexpected response.") from e
        if "<think>" in text:  # strip reasoning traces from some open models
            text = text.split("</think>")[-1].strip()
        if not text:
            raise ProviderError(self.name, "The AI service returned an empty reply.")
        return LLMResult(text=text, provider=self.name, model=self.s.llm_model)


_SUPPORT = {
    "sadness": {
        "ur": "مجھے افسوس ہے کہ آپ کا دل اداس ہے۔ آپ کے احساسات اہم ہیں۔ اگر آپ چاہیں تو بتائیں کہ کیا بات آپ کو پریشان کر رہی ہے، میں سن رہی ہوں۔",
        "roman_ur": "Mujhe afsos hai ke aap ka dil udaas hai. Aap ke ehsasaat ahem hain. Agar aap chahein to batayein kya baat pareshan kar rahi hai, main sun rahi hoon.",
        "en": "I'm sorry you're feeling low. Your feelings matter. If you'd like, tell me what's on your mind — I'm listening.",
    },
    "stress": {
        "ur": "لگتا ہے آپ پر کافی دباؤ ہے۔ ایک گہری سانس لیں۔ آئیے مسئلے کو چھوٹے حصوں میں بانٹتے ہیں — سب سے پہلے کون سا کام ضروری ہے؟",
        "roman_ur": "Lagta hai aap par kaafi dabao hai. Aik gehri saans lein. Aayein masle ko chhote hisson mein baant-te hain — sab se pehle kaun sa kaam zaroori hai?",
        "en": "It sounds like you're under a lot of pressure. Take a slow breath. Let's break it into small steps — what's the most urgent thing first?",
    },
    "loneliness": {
        "ur": "اکیلا پن محسوس کرنا بہت مشکل ہوتا ہے۔ میں یہاں بات کرنے کے لیے موجود ہوں۔ کیا کوئی دوست یا گھر والا ہے جس سے آج آپ رابطہ کر سکیں؟",
        "roman_ur": "Akela-pan mehsoos karna bohat mushkil hota hai. Main yahan baat karne ke liye maujood hoon. Kya koi dost ya ghar wala hai jis se aaj aap rabta kar sakein?",
        "en": "Feeling lonely is really hard. I'm here to talk. Is there a friend or family member you could reach out to today?",
    },
    "happiness": {
        "ur": "واہ، یہ تو بہت خوشی کی بات ہے! مبارک ہو۔ مزید بتائیں!",
        "roman_ur": "Wah, yeh to bohat khushi ki baat hai! Mubarak ho. Aur batayein!",
        "en": "That's wonderful news — congratulations! Tell me more!",
    },
    "frustration": {
        "ur": "میں سمجھ سکتی ہوں کہ یہ کتنا جھنجھلا دینے والا ہے۔ بتائیں کیا ہوا، ہم مل کر حل سوچتے ہیں۔",
        "roman_ur": "Main samajh sakti hoon ke yeh kitna frustrating hai. Batayein kya hua, hum mil kar hal sochte hain.",
        "en": "I understand how frustrating that is. Tell me what happened and we'll think it through together.",
    },
    "confusion": {
        "ur": "کوئی بات نہیں، ہم اسے آہستہ آہستہ سمجھتے ہیں۔ کون سا حصہ سب سے زیادہ الجھا رہا ہے؟",
        "roman_ur": "Koi baat nahi, hum isay aahista aahista samajhte hain. Kaun sa hissa sab se zyada uljha raha hai?",
        "en": "No problem — let's go through it slowly. Which part is most confusing?",
    },
    "encouragement": {
        "ur": "آپ جتنا سوچتے ہیں اس سے زیادہ مضبوط ہیں۔ آج بس ایک چھوٹا قدم اٹھائیں — وہ کیا ہو سکتا ہے؟",
        "roman_ur": "Aap jitna sochte hain us se zyada mazboot hain. Aaj bas aik chhota qadam uthayein — woh kya ho sakta hai?",
        "en": "You're stronger than you think. Just take one small step today — what could it be?",
    },
}
_GREET = {
    "ur": "وعلیکم السلام! میں ساتھی ہوں، آپ کی AI معاون۔ میں آپ کی کیا مدد کر سکتی ہوں؟",
    "roman_ur": "Walaikum Assalam! Main Saathi hoon, aap ki AI assistant. Main aap ki kya madad kar sakti hoon?",
    "en": "Hello! I'm Saathi, your AI assistant. How can I help you?",
}
_OFFLINE = {
    "ur": "اس سوال کے لیے آن لائن AI درکار ہے، جو ابھی دستیاب نہیں (آف لائن/ٹیسٹ موڈ)۔ میں ریمائنڈر، نوٹس، وقت، تاریخ اور حساب میں مدد کر سکتی ہوں۔",
    "roman_ur": "Is sawal ke liye online AI chahiye, jo abhi available nahi (offline/test mode). Main reminders, notes, time, date aur hisab mein madad kar sakti hoon.",
    "en": "That question needs the online AI, which isn't available right now (offline/test mode). I can still help with reminders, notes, time, date and calculations.",
}
_COMPANION_OFFLINE = {
    "ur": "(AI سمیولیشن) میں آپ کی بات سن رہا/رہی ہوں۔ مکمل گفتگو کے لیے آن لائن AI درکار ہے، جو ابھی دستیاب نہیں۔",
    "roman_ur": "(AI simulation) Main aap ki baat sun raha/rahi hoon. Mukammal guftagu ke liye online AI chahiye, jo abhi available nahi.",
    "en": "(AI simulation) I'm listening. A full conversation needs the online AI, which isn't available right now.",
}


class RuleBasedLLM(LLMProvider):
    name = "rule_based"

    async def generate(self, messages, *, language, emotion=None, mode="assistant", temperature=0.7):
        lang = language if language in ("ur", "roman_ur", "en") else ("roman_ur" if language == "pa" else "en")
        last = next((m.content for m in reversed(messages) if m.role == "user"), "").lower()
        if emotion and emotion in _SUPPORT:
            text = _SUPPORT[emotion][lang]
        elif any(g in last for g in ("assalam", "salam", "hello", "hi ", "السلام", "aoa")) or last.strip() in ("hi", "hey"):
            text = _GREET[lang]
        elif mode == "companion":
            text = _COMPANION_OFFLINE[lang]
        else:
            text = _OFFLINE[lang]
        return LLMResult(text=text, provider=self.name, model="rules-v1")


def get_llm(name: str | None = None) -> LLMProvider:
    s = get_settings()
    return {"openai_compatible": OpenAICompatibleLLM, "rule_based": RuleBasedLLM}[name or s.llm_provider](s)
