import pandas as pd
from typing import Dict, Any
from .api import fetch_all_tickers_prices

def parse_numero_br(valor) -> float:
    if isinstance(valor, (int, float)):
        return float(valor)
    valor = str(valor).strip().replace("R$", "").strip()
    if "," in valor and "." in valor:
        if valor.index(",") > valor.index("."):
            valor = valor.replace(".", "").replace(",", ".")
        else:
            valor = valor.replace(",", "")
    elif "," in valor:
        valor = valor.replace(",", ".")
    return float(valor)

def remove_sufixo_fracionario(ticker: str) -> str:
    ticker = str(ticker).strip()
    if ticker.endswith("F") and len(ticker) > 4:
        return ticker[:-1]
    return ticker

def consolidar_carteira(df: pd.DataFrame) -> Dict[str, Any]:
    """
    Consolida as operacoes em uma carteira e retorna a estrutura JSON esperada:
    {
      "total": 15420.50,
      "ativos": ["IVVB11", "PETR4"],
      "valores": [5000.00, 3000.00],
      "alocacao": [32.4, 19.5],
      "tipos": { "labels": ["ETF", "Ações"], "valores": [5000.00, 3000.00] },
      "tabela": [ ... ]
    }
    """
    # Limpeza basica das colunas
    df.columns = df.columns.str.strip().str.lower()
    
    # Normalizar nomes de colunas conforme o InfoCEI/B3 (poderia ter diferentes cabecalhos dependendo de como e exportado)
    if 'código de negociação' in df.columns:
         ticker_col = 'código de negociação'
    elif 'código' in df.columns:
         ticker_col = 'código'
    else:
         ticker_col = 'produto'  # fallback

    if 'quantidade' in df.columns:
         qtd_col = 'quantidade'
    else:
         qtd_col = 'qtd'
         
    if 'preço' in df.columns:
         preco_col = 'preço'
    else:
         preco_col = 'valor'
         
    if 'valor' in df.columns:
         valor_col = 'valor'
    else:
         valor_col = 'valor da operação'

    # Pegamos as quantidades e os preços (ou saldos em posição) das linhas
    # Isso depende muito se o arquivo do usuario e o arquivo de Posicao (em custodia) ou Movimentacao.
    # Assumindo export de "Posicao"
    df_pos = df.copy()
    
    # Processamento para pegar total por ativo
    carteira = []
    
    for i, row in df_pos.iterrows():
         if pd.isna(row.get(ticker_col)):
              continue
         ticker = remove_sufixo_fracionario(row[ticker_col])
         
         qtd = parse_numero_br(row.get(qtd_col, 0))
         if qtd == 0:
              continue
              
         preco_raw = parse_numero_br(row.get(preco_col, 0))
         valor_raw = parse_numero_br(row.get(valor_col, qtd * preco_raw))
         
         # 5 - Corrigir preço médio de ALZR e outros por desdobramentos:
         # Se a planilha tiver apenas Valor e Qtd (ex: 'Valor Atualizado'), usamos "valor / qtd" e confiamos no arquivo da B3
         if qtd > 0 and valor_raw > 0:
             preco = valor_raw / qtd
             valor = valor_raw
         else:
             preco = preco_raw
             valor = valor_raw
         
         ticker_upper = str(ticker).upper()
         tipo = "AÇÕES"
         if ticker_upper.endswith("34") or ticker_upper.endswith("35") or ticker_upper.endswith("39"):
              tipo = "STOCKS" 
         elif ticker_upper.endswith("11"):
              etfs_comuns = {'BOVA11', 'SMAL11', 'IVVB11', 'HASH11', 'NASD11', 'XINA11', 'BINA11', 'EURP11', 'GOLD11', 'QBTC11', 'DIVO11', 'PIBB11', 'SPXI11', 'BRAX11', 'ECOO11', 'MACX11', 'MATB11', 'ISUS11', 'FIND11', 'GOVE11', 'USAL11', 'ALUG11', 'KIVO11', 'FIXA11', 'BOVV11', 'CRPT11', 'TECK11'}
              if ticker_upper in etfs_comuns:
                   tipo = "ETF"
              else:
                   tipo = "FIIS"
         if "TESOURO" in ticker_upper:
              tipo = "TESOURO"
              
         produto_str = str(row.get('produto', '')).upper()
         if "TESOURO" in produto_str:
              tipo = "TESOURO"
         elif "ETF" in produto_str and tipo != "ETF":
              tipo = "ETF"
              
         carteira.append(dict(
             ativo=ticker,
             tipo=tipo,
             quantidade=qtd,
             preco_medio=preco,
             valor=valor,
             percentual=0.0 # Ajustado dps
         ))
         
    if not carteira:
         # Sem dados
         return dict(total=0, ativos=[], valores=[], alocacao=[], tipos=dict(labels=[], valores=[]), tabela=[])
         
    # Somar valores
    df_final = pd.DataFrame(carteira)
    df_agg = df_final.groupby(['ativo', 'tipo']).agg(
         quantidade=('quantidade', 'sum'),
         valor=('valor', 'sum')
    ).reset_index()
    
    # Recalcula preco (valor / qtd) e percentuais
    total = df_agg['valor'].sum()
    df_agg['preco_medio'] = df_agg['valor'] / df_agg['quantidade']
    df_agg['percentual'] = (df_agg['valor'] / total * 100).round(2)
    
    # Agrupar por tipo
    df_tipos = df_agg.groupby('tipo')['valor'].sum()
    
    ativos = df_agg['ativo'].tolist()
    precos_api = fetch_all_tickers_prices(ativos)
    
    tabela = df_agg.to_dict('records')
    
    # Pre-calcular o patrimonio total final para ser possivel ter percentuais corretos
    total_patrimonio = 0.0
    
    # Processar dados da API na tabela e calcular variacoes
    tabela_final = {} # agrupar as operacoes dentro de "Ações", "FIIs", etc
    
    for row in tabela:
        tipo = row['tipo']
        ativo = row['ativo']
        
        row['preco_atual'] = row['preco_medio'] # fallback para preco de compras se der erro
        row['variacao_rs'] = 0.0
        row['variacao_percentual'] = 0.0
        row['hoje_rs'] = 0.0
        row['hoje_percentual'] = 0.0
        
        api_data = precos_api.get(ativo)
        if api_data and api_data.get('price'):
            row['preco_atual'] = float(api_data['price'])
            
            # Valor de mercado x Valor da aplicacao
            valor_investido = row['valor']
            valor_patrimonio = row['preco_atual'] * row['quantidade']
            row['valor_patrimonio'] = round(valor_patrimonio, 2)
            
            diff = valor_patrimonio - valor_investido
            if valor_investido > 0:
                row['variacao_percentual'] = (diff / valor_investido) * 100
            
            row['variacao_rs'] = diff
            
            val_dia = float(api_data.get('variation_value') or 0.0)
            pct_dia = float(api_data.get('variation_percent') or 0.0)
            
            row['hoje_rs'] = val_dia * row['quantidade']
            row['hoje_percentual'] = pct_dia
        else:
            row['valor_patrimonio'] = row['valor']
            
        total_patrimonio += row['valor_patrimonio']
            
        if tipo not in tabela_final:
            tabela_final[tipo] = {
                "nome": tipo,
                "ativos": [],
                "total_investido": 0.0,
                "total_patrimonio": 0.0,
                "total_hoje_rs": 0.0,
                "total_variacao_rs": 0.0
            }
            
        tabela_final[tipo]["ativos"].append(row)
        tabela_final[tipo]["total_investido"] += row['valor']
        tabela_final[tipo]["total_patrimonio"] += row['valor_patrimonio']
        tabela_final[tipo]["total_hoje_rs"] += row['hoje_rs']
        tabela_final[tipo]["total_variacao_rs"] += row['variacao_rs']
        
    for k, v in tabela_final.items():
        inv = v["total_investido"]
        pat = v["total_patrimonio"]
        
        v["alocacao_percentual"] = (pat / total_patrimonio * 100) if total_patrimonio > 0 else 0
        v["total_variacao_percentual"] = (v["total_variacao_rs"] / inv * 100) if inv > 0 else 0
        v["total_hoje_percentual"] = (v["total_hoje_rs"] / (pat - v["total_hoje_rs"]) * 100) if (pat - v["total_hoje_rs"]) > 0 else 0
        
        v["total_investido"] = round(inv, 2)
        v["total_patrimonio"] = round(pat, 2)
        v["total_hoje_rs"] = round(v["total_hoje_rs"], 2)
        v["total_variacao_rs"] = round(v["total_variacao_rs"], 2)
        v["total_variacao_percentual"] = round(v["total_variacao_percentual"], 2)
        v["total_hoje_percentual"] = round(v["total_hoje_percentual"], 2)
        v["alocacao_percentual"] = round(v["alocacao_percentual"], 2)
    
    return dict(
         total=round(total_patrimonio, 2),
         ativos=ativos,
         valores=df_agg['valor'].round(2).tolist(),
         alocacao=df_agg['percentual'].tolist(),
         tipos=dict(
              labels=df_tipos.index.tolist(),
              valores=df_tipos.values.round(2).tolist()
         ),
         tabela_por_segmento=list(tabela_final.values())
    )
