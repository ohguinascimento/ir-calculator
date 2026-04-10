import pandas as pd
from io import BytesIO

def ler_xlsx(arquivo):
    """
    Lê o arquivo xlsx, procurando a linha de cabecalho correta (que contenha 'Produto')
    """
    # Ler primeiro como texto/lista para encontrar o index do header
    bytes_data = arquivo.read()
    
    # Podemos tentar ler com pandas limitando as primeiras linhas pra procurar 'Produto'
    # mas o read_excel já aceita skiprows se a gente souber, ou buscar iterativamente
    
    df_temp = pd.read_excel(BytesIO(bytes_data), nrows=20, header=None)
    header_idx = 0
    
    for i, row in df_temp.iterrows():
        # Transforma a linha em string e procura 'Produto' (case insensitive)
        linha_str = ' '.join([str(x).lower() for x in row.values])
        if 'produto' in linha_str or 'código de negociação' in linha_str:
            header_idx = i
            break
            
    # Ler o arquivo de verdade usando o index como header
    df = pd.read_excel(BytesIO(bytes_data), header=header_idx)
    return df
