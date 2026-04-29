# =============================================================================
# 文件: rag_chain.py
# 描述: RAG 核心模块
#       - load_vectorstore() : 加载已构建好的 ChromaDB 向量库
#       - rag_answer()       : 检索 + 调用 DeepSeek API 生成回答
# =============================================================================

import os
from pathlib import Path
from langchain_community.vectorstores import Chroma
from langchain_huggingface import HuggingFaceEmbeddings
from openai import AsyncOpenAI

# -----------------------------------------------------------------------------
# 配置项
# -----------------------------------------------------------------------------
CHROMA_DIR  = Path(__file__).parent / "chroma_db"   # 与 ingest.py 保持一致
EMBED_MODEL = r"C:\Users\15893\bge-m3"              # 本地模型路径，与 ingest.py 保持一致
TOP_K       = 3                                      # 检索返回最相似的前 K 个片段

# DeepSeek API 配置
# [🔌 模型接入点] 将 YOUR_DEEPSEEK_API_KEY 替换为真实的 DeepSeek API Key
# 申请地址：https://platform.deepseek.com/
DEEPSEEK_API_KEY  = os.getenv("DEEPSEEK_API_KEY", "YOUR_DEEPSEEK_API_KEY")
DEEPSEEK_BASE_URL = "https://api.deepseek.com"
DEEPSEEK_MODEL    = "deepseek-chat"

# 系统提示词
SYSTEM_PROMPT = """\
你是一位专业的羊病诊断与防治专家，拥有丰富的兽医临床经验。
请严格根据提供的参考资料回答用户问题，给出具体的诊断分析和防治建议。
如果参考资料中没有相关信息，请如实告知，不要编造内容。
回答请使用简洁专业的中文，并分点列出关键信息。
"""

# 全局缓存（避免每次请求都重新加载模型）
_embeddings  = None
_vectorstore = None


# =============================================================================
# 初始化：加载 Embedding 模型和向量库
# =============================================================================
def _get_embeddings():
    """懒加载 Embedding 模型（全局单例）"""
    global _embeddings
    if _embeddings is None:
        try:
            import torch
            device = "cuda" if torch.cuda.is_available() else "cpu"
        except ImportError:
            device = "cpu"
        _embeddings = HuggingFaceEmbeddings(
            model_name=EMBED_MODEL,
            model_kwargs={"device": device},
            encode_kwargs={"normalize_embeddings": True},
        )
    return _embeddings


def load_vectorstore():
    """
    加载本地 ChromaDB 向量库。
    必须先运行 ingest.py 构建向量库后才能调用此函数。
    """
    global _vectorstore
    if _vectorstore is None:
        if not CHROMA_DIR.exists():
            raise FileNotFoundError(
                f"向量库不存在: {CHROMA_DIR}\n请先运行: python ingest.py"
            )
        import chromadb as _chromadb
        chroma_client = _chromadb.PersistentClient(path=str(CHROMA_DIR))
        _vectorstore = Chroma(
            client=chroma_client,
            collection_name="sheep_disease",
            embedding_function=_get_embeddings(),
        )
    return _vectorstore


# =============================================================================
# RAG 检索 + DeepSeek 生成
# =============================================================================
async def rag_answer(user_question: str) -> dict:
    """
    RAG 完整流程：
      1. 将用户问题向量化
      2. 在 ChromaDB 中相似度检索，获取最相关文档片段
      3. 拼接 Prompt（参考资料 + 用户问题）
      4. 调用 DeepSeek API 生成回答

    [🔌 模型接入点] 替换为其他 LLM 只需修改 base_url 和 model：
      - OpenAI GPT : base_url="https://api.openai.com/v1", model="gpt-4o"
      - 智谱 GLM  : base_url="https://open.bigmodel.cn/api/paas/v4", model="glm-4"
      - 阿里通义  : base_url="https://dashscope.aliyuncs.com/compatible-mode/v1", model="qwen-max"
    """
    # Step 1 & 2：检索相关文档片段
    vs = load_vectorstore()
    docs = vs.similarity_search(user_question, k=TOP_K)

    if not docs:
        return {
            "reply": "抱歉，未在知识库中检索到相关内容，请尝试换一种描述方式。",
            "sources": [],
        }

    # Step 3：构建 RAG Prompt
    context_parts = []
    sources = []
    for i, doc in enumerate(docs, 1):
        title = doc.metadata.get("title", "未知章节")
        context_parts.append(f"【参考资料{i}】{title}\n{doc.page_content}")
        sources.append(title)

    context = "\n\n".join(context_parts)
    prompt = f"请根据以下参考资料回答用户问题。\n\n{context}\n\n用户问题：{user_question}"

    # Step 4：调用 DeepSeek API
    import httpx
    client = AsyncOpenAI(
        api_key=DEEPSEEK_API_KEY,
        base_url=DEEPSEEK_BASE_URL,
        http_client=httpx.AsyncClient(trust_env=False),
    )
    response = await client.chat.completions.create(
        model=DEEPSEEK_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user",   "content": prompt},
        ],
        temperature=0.3,
        max_tokens=1024,
    )
    reply = response.choices[0].message.content.strip()

    return {
        "reply": reply,
        "sources": list(dict.fromkeys(sources)),
    }
