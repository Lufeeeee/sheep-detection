# 查看向量库中所有疾病标题

import chromadb

client = chromadb.PersistentClient(path=r'E:\system\sheep-detection\backend\chroma_db')
col = client.get_collection('sheep_disease')

print(f'向量库共 {col.count()} 条记录\n')

# 获取所有记录的 metadata
results = col.get(include=['metadatas', 'documents'])

# 统计所有疾病标题
titles = {}
for i, meta in enumerate(results['metadatas']):
    title = meta.get('title', '未知')
    if title not in titles:
        titles[title] = []
    titles[title].append(results['documents'][i][:60])

print(f'共 {len(titles)} 个疾病/章节：\n')
for title, docs in titles.items():
    print(f'【{title}】- {len(docs)} 个片段')
    print(f'   内容预览: {docs[0]}...')
    print()
