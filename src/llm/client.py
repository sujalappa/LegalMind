"""
LLM client for OpenAI-compatible APIs (Z.AI/GLM and HF Router).
"""

from __future__ import annotations

import logging
import os
import random
import time
from pathlib import Path
from typing import Iterator, List, Optional

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage

# Load .env file if it exists
project_root = Path(__file__).resolve().parents[2]
env_file = project_root / ".env"
if env_file.exists():
    load_dotenv(env_file)


# Z.AI / GLM: set LLM_BASE_URL + LLM_API_KEY to use glm-4.7-flash etc.
LLM_BASE_URL = os.getenv("LLM_BASE_URL")
LLM_API_KEY = os.getenv("LLM_API_KEY")
LLM_MODEL = os.getenv("LLM_MODEL", "glm-4.7-flash")

# HF Router (for tutor chat)
HF_ROUTER_BASE_URL = os.getenv("HF_ROUTER_BASE_URL", "https://router.huggingface.co/v1")
HF_ROUTER_API_KEY = os.getenv("HF_ROUTER_API_KEY") or os.getenv("HF_TOKEN")
HF_ROUTER_MODEL = os.getenv("HF_ROUTER_MODEL", "MiniMaxAI/MiniMax-M2.7:fireworks-ai")

logger = logging.getLogger(__name__)


class LLMClient:
    """LangChain-powered chat client (Z.AI/GLM, HF Router, etc.)."""

    def __init__(
        self,
        model_name: Optional[str] = None,
        api_token: Optional[str] = None,
        base_url: Optional[str] = None,
    ):
        self.model_name = model_name or LLM_MODEL
        self.base_url = base_url or (LLM_BASE_URL or "")
        api_key = api_token or (LLM_API_KEY or "")

        if not self.base_url or not api_key:
            raise ValueError(
                "API base_url and key required. Set LLM_BASE_URL + LLM_API_KEY (for Z.AI) "
                "or pass them explicitly."
            )
            
        self.client = ChatOpenAI(
            model=self.model_name,
            api_key=api_key,
            base_url=self.base_url,
            max_retries=2,
            timeout=60.0,
        )

    def generate_single(
        self,
        prompt: str,
        max_tokens: int = 2048,
        temperature: float = 0.7,
        top_p: float = 0.9,
        stop: Optional[List[str]] = None,
        max_retries: int = 3,
        response_format: Optional[dict] = None,
        timeout: Optional[float] = None,
    ) -> str:
        """Generate text for a single prompt."""
        results = self.generate(
            [prompt], max_tokens, temperature, top_p, stop, max_retries, response_format, timeout
        )
        return results[0] if results else ""

    def generate(
        self,
        prompts: List[str],
        max_tokens: int = 2048,
        temperature: float = 0.7,
        top_p: float = 0.9,
        stop: Optional[List[str]] = None,
        max_retries: int = 3,
        response_format: Optional[dict] = None,
        timeout: Optional[float] = None,
    ) -> List[str]:
        """Generate text for a batch of prompts with rate limiting."""
        results = []
        for i, prompt in enumerate(prompts):
            retry_count = 0
            while retry_count < max_retries:
                try:
                    stop_param = stop[:1] if stop else None
                    kwargs = {
                        "max_tokens": max_tokens,
                        "temperature": temperature,
                        "top_p": top_p,
                        "stop": stop_param,
                    }
                    if response_format is not None:
                        # LangChain handles structured output differently, but we can pass raw kwargs to the underlying model if needed.
                        # For simple json_object format, we pass it via model_kwargs.
                        kwargs["model_kwargs"] = {"response_format": response_format}
                    if timeout is not None:
                        kwargs["timeout"] = timeout

                    msg = HumanMessage(content=prompt)
                    
                    # We create a specific client instance for this call to pass the parameters
                    temp_client = ChatOpenAI(
                        model=self.model_name,
                        api_key=self.client.openai_api_key,
                        base_url=self.client.openai_api_base,
                        max_retries=0, # we handle retries manually here
                        **kwargs
                    )
                    
                    response = temp_client.invoke([msg])
                    generated_text = response.content or ""
                    
                    if not generated_text.strip():
                        logger.warning("Empty response from API for prompt %s", i + 1)
                    
                    results.append(generated_text.strip())
                    break

                except Exception as e:
                    error_str = str(e)
                    if (
                        "429" in error_str
                        or "concurrency" in error_str.lower()
                        or "1302" in error_str
                    ):
                        retry_count += 1
                        if retry_count >= max_retries:
                            logger.warning(
                                "Rate limit exceeded after %s retries. Skipping prompt.",
                                max_retries,
                            )
                            results.append("")
                            time.sleep(10 + random.uniform(0, 5))
                            break
                        backoff = (2**retry_count) * 3 + random.uniform(0, 3)
                        logger.warning(
                            "Rate limit hit. Retrying in %s s (attempt %s/%s)",
                            round(backoff, 1),
                            retry_count,
                            max_retries,
                        )
                        time.sleep(backoff)
                    else:
                        logger.error("Error calling API: %s", e)
                        results.append("")
                        time.sleep(2)
                        break

        return results

    def stream(
        self,
        prompt: str,
        max_tokens: int = 2048,
        temperature: float = 0.7,
        top_p: float = 0.9,
        stop: Optional[List[str]] = None,
    ) -> Iterator[str]:
        """Stream text generation for a single prompt."""
        stop_param = stop[:1] if stop else None
        
        temp_client = ChatOpenAI(
            model=self.model_name,
            api_key=self.client.openai_api_key,
            base_url=self.client.openai_api_base,
            max_tokens=max_tokens,
            temperature=temperature,
            top_p=top_p,
            stop=stop_param,
            streaming=True
        )
        
        msg = HumanMessage(content=prompt)
        
        try:
            for chunk in temp_client.stream([msg]):
                if chunk.content:
                    yield chunk.content

        except Exception as e:
            logger.error("Error streaming from API: %s", e)
            yield ""


def create_client(
    model_name: Optional[str] = None,
    base_url: Optional[str] = None,
    api_key: Optional[str] = None,
) -> LLMClient:
    """Create a Z.AI/GLM client from env vars or explicit args."""
    return LLMClient(
        model_name=model_name,
        api_token=api_key,
        base_url=base_url,
    )


def create_tutor_client(
    model_name: Optional[str] = None,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
) -> LLMClient:
    """Create an HF Router client for the tutor chat."""
    key = api_key or HF_ROUTER_API_KEY
    url = base_url or HF_ROUTER_BASE_URL
    model = model_name or HF_ROUTER_MODEL
    if not key:
        raise ValueError(
            "HF Router API key required. Set HF_ROUTER_API_KEY or HF_TOKEN env var."
        )
    return LLMClient(
        model_name=model,
        api_token=key,
        base_url=url,
    )
