# =============================================================================
# 文件: ingest.py
# 描述: RAG 第一步 + 第二步 + 第三步
#       读取 Word 文档 -> 按疾病分块 -> 向量化 -> 存入 ChromaDB
# 运行: conda activate torchx
#       python ingest.py
# =============================================================================

import re
from pathlib import Path
from docx import Document
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import Chroma
from langchain_huggingface import HuggingFaceEmbeddings

# -----------------------------------------------------------------------------
# 配置项
# -----------------------------------------------------------------------------
DOCX_PATH = Path(__file__).parent / "简明羊病诊断与防治原色图谱.docx"  # Word 文档路径
CHROMA_DIR = Path(__file__).parent / "chroma_db"  # 向量库持久化目录
EMBED_MODEL = r"C:\Users\15893\bge-m3"  # 本地模型路径（手动下载后放置于此）
# [🔌 模型接入点] 如需替换为 API Embedding，修改下方 get_embeddings() 函数


# =============================================================================
# 第一步：读取 Word 文档并按疾病分块
# =============================================================================
def load_and_chunk_docx(docx_path: Path) -> list:
    """
    读取 .docx 文件，按“疾病标题”分块。

    适配当前文档格式：
    - 章节行常见为：**第一章 传染病**
    - 疾病行常见为：**炭疽**后直接跟疾病描述

    目标：细分到每种疾病 1 个 chunk（你的文档应约 88 种）。
    """
    print(f"[1/3] 正在读取文档: {docx_path}")
    doc = Document(docx_path)

    chapter_keywords = ("传染病", "寄生虫病", "内科病", "外科病", "产科病", "代谢与中毒病")

    def _extract_bold_title(text: str):
        """提取段首 **标题**，返回 (title, rest_text)；提取不到返回 (None, text)。"""
        m = re.match(r"^\*\*\s*(.+?)\s*\*\*(.*)$", text)
        if not m:
            return None, text
        return m.group(1).strip(), m.group(2).strip()

    chunks = []
    current_category = "未分类"
    current_title = None
    current_lines = []

    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue

        bold_title, rest = _extract_bold_title(text)

        # 1) 章节标题（第一章/第二章...）
        if bold_title and any(k in bold_title for k in chapter_keywords):
            current_category = bold_title
            continue

        # 2) 疾病标题（段首有 **标题** 且不是章节）
        if bold_title:
            if current_title and current_lines:
                chunks.append(
                    {
                        "title": current_title,
                        "category": current_category,
                        "content": "\n".join(current_lines),
                    }
                )

            current_title = bold_title
            current_lines = [rest] if rest else []
            continue

        # 3) 普通正文，追加到当前疾病
        if current_title:
            current_lines.append(text)

    if current_title and current_lines:
        chunks.append(
            {
                "title": current_title,
                "category": current_category,
                "content": "\n".join(current_lines),
            }
        )

    print(f"    共分出 {len(chunks)} 个疾病文本块")
    for i, c in enumerate(chunks[:10]):
        print(f"    [{i + 1}] {c['category']} / {c['title']} ({len(c['content'])} 字)")

    return chunks


# =============================================================================
# 第二步：初始化 Embedding 模型
# =============================================================================
def get_embeddings():
    """
    加载本地 HuggingFace Embedding 模型 BGE-m3。
    首次运行会自动从 HuggingFace 下载模型到本地缓存（约 2GB），之后离线可用。

    [🔌 模型接入点] 替换为 API Embedding 示例（免费额度）：
    # 使用智谱 AI Embedding（需申请 API Key）：
    # from langchain_community.embeddings import ZhipuAIEmbeddings
    # return ZhipuAIEmbeddings(api_key="your-zhipu-key")
    #
    # 使用阿里通义 Embedding（需申请 API Key）：
    # from langchain_community.embeddings import DashScopeEmbeddings
    # return DashScopeEmbeddings(model="text-embedding-v2", dashscope_api_key="your-key")
    """
    print(f"[2/3] 正在加载 Embedding 模型: {EMBED_MODEL}")
    print("      首次运行将自动下载模型（约 2GB），请耐心等待...")
    embeddings = HuggingFaceEmbeddings(
        model_name=EMBED_MODEL,
        model_kwargs={"device": "cuda" if _has_cuda() else "cpu"},  # 有 GPU 则自动使用
        encode_kwargs={"normalize_embeddings": True},  # BGE 模型需要归一化
    )
    print("      模型加载完成")
    return embeddings


def _has_cuda():
    try:
        import torch

        return torch.cuda.is_available()
    except ImportError:
        return False


# =============================================================================
# 第三步：构建 ChromaDB 向量数据库
# =============================================================================
def build_vectorstore(chunks: list, embeddings):
    """
    将文本块向量化后存入 ChromaDB 本地持久化数据库。
    """
    print(f"[3/3] 正在构建 ChromaDB 向量数据库: {CHROMA_DIR}")

    # 将 chunks 转为 LangChain Document 格式
    from langchain.schema import Document as LCDocument

    docs = [
        LCDocument(
            page_content=chunk["content"],
            metadata={
                "title": chunk["title"],
                "category": chunk.get("category", "未分类"),
                "source": str(DOCX_PATH.name),
            },
        )
        for chunk in chunks
    ]

    # 如果 chunk 过大（超过 1000 字），再细分一次
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=100,
        separators=["\n\n", "\n", "。", "；", " ", ""],
    )
    split_docs = splitter.split_documents(docs)
    print(f"    细分后共 {len(split_docs)} 个向量片段")

    # 存入 ChromaDB（使用 PersistentClient 确保持久化）
    import chromadb as _chromadb

    chroma_client = _chromadb.PersistentClient(path=str(CHROMA_DIR))

    # 如果已有同名集合则先删除，避免重复
    try:
        chroma_client.delete_collection("sheep_disease")
        print("    已清除旧向量集合")
    except Exception:
        pass

    vectorstore = Chroma.from_documents(
        documents=split_docs,
        embedding=embeddings,
        client=chroma_client,
        collection_name="sheep_disease",
    )
    print(f"    ✅ 向量数据库构建完成，已保存到: {CHROMA_DIR}")
    return vectorstore


# =============================================================================
# 主入口
# =============================================================================
if __name__ == "__main__":
    if not DOCX_PATH.exists():
        print(f"❌ 错误：找不到文档文件: {DOCX_PATH}")
        print("   请将 Word 文档放置到 backend/ 目录下，文件名为：简明羊病诊断与防治原色图谱.docx")
        exit(1)

    chunks = load_and_chunk_docx(DOCX_PATH)
    embeddings = get_embeddings()
    vectorstore = build_vectorstore(chunks, embeddings)

    # 简单测试检索
    print("\n[测试] 检索：'羊抽搐磨牙怎么办'")
    results = vectorstore.similarity_search("羊抽搐磨牙怎么办", k=2)
    for r in results:
        print(f"  - {r.metadata['title']}: {r.page_content[:80]}...")
