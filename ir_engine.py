import pandas as pd
from pathlib import Path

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

def calcula_core(df: pd.DataFrame):
    """Lógica pura de cálculo (extraída do script principal)"""
    df = df.sort_values("Data").reset_index(drop=True)
    resumo_linhas, detalhe_vendas, posicoes_por_ano, historico_auditoria = [], [], [], []

    for (ticker, mercado), grupo in df.groupby(["Ticker", "Mercado"], sort=False):
        qtd_atual, custo_total, ano_anterior = 0.0, 0.0, None
        
        for data_dia, grupo_dia in grupo.groupby(grupo["Data"].dt.normalize()):
            ano = data_dia.year
            compras_dia = grupo_dia[grupo_dia["Tipo"] == "Compra"]
            vendas_dia = grupo_dia[grupo_dia["Tipo"] == "Venda"]
            
            qtd_compra_dia = compras_dia["Qtd"].sum()
            val_compra_dia = compras_dia["Valor"].sum()
            qtd_venda_dia = vendas_dia["Qtd"].sum()
            val_venda_dia = vendas_dia["Valor"].sum()

            qtd_dt = min(qtd_compra_dia, qtd_venda_dia)
            if qtd_dt > 0:
                pm_compra_dt = val_compra_dia / qtd_compra_dia
                pm_venda_dt = val_venda_dia / qtd_venda_dia
                detalhe_vendas.append({
                    "Ano": ano, "Mercado": mercado, "Ticker": ticker,
                    "Data Venda": data_dia.strftime("%d/%m/%Y"),
                    "Estratégia": "Day Trade", "Lucro/Prejuízo": (pm_venda_dt - pm_compra_dt) * qtd_dt,
                    "Total Venda": pm_venda_dt * qtd_dt
                })

            qtd_swing = qtd_venda_dia - qtd_dt
            if qtd_swing > 0 and qtd_atual > 0:
                pm_estoque = custo_total / qtd_atual
                pm_venda_swing = val_venda_dia / qtd_venda_dia
                detalhe_vendas.append({
                    "Ano": ano, "Mercado": mercado, "Ticker": ticker,
                    "Data Venda": data_dia.strftime("%d/%m/%Y"),
                    "Estratégia": "Swing Trade", "Lucro/Prejuízo": (pm_venda_swing - pm_estoque) * qtd_swing,
                    "Total Venda": pm_venda_swing * qtd_swing
                })
                custo_total -= (pm_estoque * qtd_swing)
                qtd_atual -= qtd_swing

            qtd_sobra_compra = qtd_compra_dia - qtd_dt
            if qtd_sobra_compra > 0:
                pm_compra_dia = val_compra_dia / qtd_compra_dia
                qtd_atual += qtd_sobra_compra
                custo_total += (pm_compra_dia * qtd_sobra_compra)

        pm_atual = (custo_total / qtd_atual) if qtd_atual > 0 else 0.0
        resumo_linhas.append({
            "Mercado": mercado, "Ticker": ticker, "Qtd": qtd_atual, 
            "Custo Total": custo_total, "PM": pm_atual
        })

    return pd.DataFrame(resumo_linhas), pd.DataFrame(detalhe_vendas)

def salvar_para_financas(df_resumo, db_path="financeiro.db"):
    """Exemplo de como integrar salvando em um banco compartilhado"""
    import sqlite3
    conn = sqlite3.connect(db_path)
    df_resumo.to_sql("investimentos_sumario", conn, if_exists="replace", index=False)
    conn.close()