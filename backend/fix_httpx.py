p = r'E:\system\sheep-detection\backend\rag_chain.py'
with open(p, 'r', encoding='utf-8') as f:
    lines = f.readlines()

for i, line in enumerate(lines):
    if 'import httpx' in line and lines[i+1].strip().startswith('client = AsyncOpenAI'):
        # 找到 http_client 那行，替换掉
        for j in range(i, min(i+10, len(lines))):
            if 'http_client=httpx.AsyncClient()' in lines[j]:
                lines[j] = '        http_client=httpx.AsyncClient(trust_env=False),\n'
                print(f'fixed line {j+1}')
                break
        break
    if 'http_client=httpx.AsyncClient()' in line:
        lines[i] = line.replace('http_client=httpx.AsyncClient()', 'http_client=httpx.AsyncClient(trust_env=False)')
        print(f'fixed line {i+1}')
        break

with open(p, 'w', encoding='utf-8', newline='\n') as f:
    f.writelines(lines)
print('done')
