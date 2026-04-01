"""
Calcula preço médio de compra e lucro/prejuízo por ticker.
Gera abas separadas por ANO no Excel de saída (para IR).

Suporta três formatos de arquivo:
  - Nacional        : Excel (.xlsx) exportado do site B3 / Investidor B3
  - Internacional   : xlsx da corretora com ativos internacionais
  - Status Invest   : xlsx exportado do Status Invest — contém tudo (Ações, Stocks,
                      Tesouro Direto, ETF Exterior) em um único arquivo, com coluna Categoria

Uso:
    python3 seven-biz-calculate.py
    (ajuste as variáveis abaixo e coloque os arquivos na mesma pasta)
"""
import pandas as pd
from pathlib import Path
import streamlit as st
import io
import ir_engine  # Importa o novo motor


def remove_sufixo_fracionario(ticker: str) -> str:
    """Remove o 'F' final de mercado fracionário (VIVT3F→VIVT3). Não toca em nomes como HFOF11."""
    ticker = ticker.strip()
    if ticker.endswith("F"):
        return ticker[:-1]
    return ticker


def parse_numero_br(valor) -> float:
    """Converte '1.234,56' ou '1,234.56' ou 1234.56 para float."""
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


def carrega_nacional(arquivo) -> pd.DataFrame:
    """Lê o xlsx exportado do Investidor B3."""
    df = pd.read_excel(arquivo)
    df.columns = df.columns.str.strip()
    df["Ticker"]  = df["Código de Negociação"].apply(remove_sufixo_fracionario)
    df["Tipo"]    = df["Tipo de Movimentação"].str.strip()
    df["Qtd"]     = pd.to_numeric(df["Quantidade"], errors="coerce")
    df["Preco"]   = df["Preço"].apply(parse_numero_br)
    df["Valor"]   = df["Valor"].apply(parse_numero_br)
    df["Data"]    = pd.to_datetime(df["Data do Negócio"], dayfirst=True)
    df["Mercado"] = "Nacional"
    return df[["Data", "Ticker", "Tipo", "Qtd", "Preco", "Valor", "Mercado"]]


def carrega_internacional(arquivo) -> pd.DataFrame:
    """
    Lê o xlsx exportado pela corretora para ativos internacionais.
    Colunas esperadas:
      Data operação | Categoria | Código Ativo | Operação C/V | Quantidade | Preço unitário | ...
    Também suporta TXT/TSV (tab-separado, sem cabeçalho):
      Data | TipoAtivo | Ticker | C/V | Qtd | Preço | Corretora | t1..t4
    """
    nome_arquivo = getattr(arquivo, "name", str(arquivo))
    ext = Path(nome_arquivo).suffix.lower()

    if ext in (".xlsx", ".xls"):
        df = pd.read_excel(arquivo)
        df.columns = df.columns.str.strip()
        df["Data"]    = pd.to_datetime(df["Data operação"], dayfirst=True, errors="coerce")
        df["Ticker"]  = df["Código Ativo"].str.strip()
        df["Tipo"]    = df["Operação C/V"].str.strip().map({"C": "Compra", "V": "Venda"})
        df["Qtd"]     = df["Quantidade"].apply(parse_numero_br)
        df["Preco"]   = df["Preço unitário"].apply(parse_numero_br)
        df["Valor"]   = df["Qtd"] * df["Preco"]
    else:
        # fallback: TSV sem cabeçalho
        colunas = ["Data", "TipoAtivo", "Ticker", "CV", "Qtd", "Preco",
                   "Corretora", "t1", "t2", "t3", "t4"]
        df = pd.read_csv(arquivo, sep="\t", header=None, names=colunas,
                         decimal=",", thousands=".")
        df["Data"]    = pd.to_datetime(df["Data"], dayfirst=True, errors="coerce")
        df["Ticker"]  = df["Ticker"].str.strip()
        df["Tipo"]    = df["CV"].str.strip().map({"C": "Compra", "V": "Venda"})
        df["Qtd"]     = df["Qtd"].apply(parse_numero_br)
        df["Preco"]   = df["Preco"].apply(parse_numero_br)
        df["Valor"]   = df["Qtd"] * df["Preco"]

    df["Mercado"] = "Internacional"
    return df[["Data", "Ticker", "Tipo", "Qtd", "Preco", "Valor", "Mercado"]]


# Mapeamento de Categoria do Status Invest → Mercado usado no relatório
_CATEGORIA_PARA_MERCADO = {
    "Ações":         "Nacional",
    "FII":           "Nacional",
    "Tesouro direto": "Tesouro Direto",
    "Stocks":        "Internacional",
    "ETF Exterior":  "Internacional",
    "ETF":           "Nacional",
    "BDR":           "Nacional",
}


def carrega_status_invest(arquivo) -> pd.DataFrame:
    """
    Lê o xlsx exportado do Status Invest (contém ativos nacionais, internacionais e tesouro).
    Colunas esperadas:
      Data operação | Categoria | Código Ativo | Operação C/V | Quantidade | Preço unitário | ...
    """
    df = pd.read_excel(arquivo)
    df.columns = df.columns.str.strip()

    df["Data"]   = pd.to_datetime(df["Data operação"], dayfirst=True, errors="coerce")
    df["Ticker"] = df["Código Ativo"].str.strip()
    df["Tipo"]   = df["Operação C/V"].str.strip().map({"C": "Compra", "V": "Venda"})
    df["Qtd"]    = df["Quantidade"].apply(parse_numero_br)
    df["Preco"]  = df["Preço unitário"].apply(parse_numero_br)
    df["Valor"]  = df["Qtd"] * df["Preco"]

    # Mapeia Categoria → Mercado; categorias desconhecidas ficam como "Outro"
    df["Mercado"] = df["Categoria"].str.strip().map(_CATEGORIA_PARA_MERCADO).fillna("Outro")

    categorias_desconhecidas = set(df[df["Mercado"] == "Outro"]["Categoria"].unique())
    if categorias_desconhecidas:
        st.warning(f"Categorias não mapeadas (serão salvas como 'Outro'): {categorias_desconhecidas}")

    return df[["Data", "Ticker", "Tipo", "Qtd", "Preco", "Valor", "Mercado"]]


def calcula(df: pd.DataFrame):
    """
    Calcula preço médio acumulado e detalha cada venda com o ano da operação.
    O preço médio de compra é cumulativo (não reseta por ano).
    O lucro/prejuízo é registrado no ano em que a venda ocorreu.
    Retorna também a posição em carteira ao final de cada ano (para declaração IR).
    """
    df = df.sort_values("Data").reset_index(drop=True)

    resumo_linhas    = []
    detalhe_vendas   = []
    posicoes_por_ano = []   # snapshot ao final de cada ano calendário
    historico_auditoria = [] # Memória de cálculo passo a passo

    for (ticker, mercado), grupo in df.groupby(["Ticker", "Mercado"], sort=False):
        grupo = grupo.sort_values("Data")

        qtd_atual    = 0.0
        custo_total  = 0.0
        ano_anterior = None

        def _snapshot(ano_ref, qtd=None, custo=None):
            q = qtd   if qtd   is not None else qtd_atual
            c = custo if custo is not None else custo_total
            pm = (c / q) if q > 0 else 0.0
            posicoes_por_ano.append({
                "Ano":           ano_ref,
                "Mercado":       mercado,
                "Ticker":        ticker,
                "Qtd em 31/12":  round(q, 6),
                "Custo Total":   round(c, 2),
                "Preço Médio":   round(pm, 4),
            })

        # Agrupamos por dia para identificar Day Trade (compra e venda no mesmo dia)
        for data_dia, grupo_dia in grupo.groupby(grupo["Data"].dt.normalize()):
            ano = data_dia.year
            
            if ano_anterior is not None and ano != ano_anterior:
                for a in range(ano_anterior, ano):
                    _snapshot(a)
            ano_anterior = ano

            compras_dia = grupo_dia[grupo_dia["Tipo"] == "Compra"]
            vendas_dia = grupo_dia[grupo_dia["Tipo"] == "Venda"]
            
            qtd_compra_dia = compras_dia["Qtd"].sum()
            val_compra_dia = compras_dia["Valor"].sum()
            qtd_venda_dia = vendas_dia["Qtd"].sum()
            val_venda_dia = vendas_dia["Valor"].sum()

            # 1. Identifica Day Trade (mínimo entre compra e venda no mesmo dia)
            qtd_dt = min(qtd_compra_dia, qtd_venda_dia)
            if qtd_dt > 0:
                pm_compra_dt = val_compra_dia / qtd_compra_dia
                pm_venda_dt = val_venda_dia / qtd_venda_dia
                lucro_dt = (pm_venda_dt - pm_compra_dt) * qtd_dt
                
                detalhe_vendas.append({
                    "Ano": ano, "Mercado": mercado, "Ticker": ticker,
                    "Data Venda": data_dia.strftime("%d/%m/%Y"),
                    "Estratégia": "Day Trade",
                    "Qtd Vendida": round(qtd_dt, 6),
                    "Preço Médio Compra": round(pm_compra_dt, 4),
                    "Preço Médio Venda": round(pm_venda_dt, 4),
                    "Total Venda": round(pm_venda_dt * qtd_dt, 2),
                    "Lucro/Prejuízo": round(lucro_dt, 2),
                })
                
                historico_auditoria.append({
                    "Data": data_dia.strftime("%d/%m/%Y"),
                    "Ticker": ticker,
                    "Operação": "Day Trade (Venda/Compra)",
                    "Qtd Op": round(qtd_dt, 6),
                    "Preço Op": round(pm_venda_dt, 4),
                    "Saldo Qtd": round(qtd_atual, 6),
                    "Custo Acumulado": round(custo_total, 2),
                    "PM Resultante": round(custo_total/qtd_atual, 4) if qtd_atual > 0 else 0
                })

            # 2. Processa Swing Trade (Vendas que excedem o que foi comprado hoje)
            qtd_swing = qtd_venda_dia - qtd_dt
            if qtd_swing > 0:
                if qtd_atual > 0:
                    qtd_antes = qtd_atual
                    custo_antes = custo_total
                    pm_estoque = custo_antes / qtd_antes
                    pm_venda_swing = val_venda_dia / qtd_venda_dia
                    lucro_swing = (pm_venda_swing - pm_estoque) * qtd_swing
                    
                    detalhe_vendas.append({
                        "Ano": ano, "Mercado": mercado, "Ticker": ticker,
                        "Data Venda": data_dia.strftime("%d/%m/%Y"),
                        "Estratégia": "Swing Trade",
                        "Qtd Antes": round(qtd_antes, 6),
                        "PM Estoque": round(pm_estoque, 4),
                        "Qtd Vendida": round(qtd_swing, 6),
                        "Preço Médio Compra": round(pm_estoque, 4),
                        "Preço Médio Venda": round(pm_venda_swing, 4),
                        "Total Venda": round(pm_venda_swing * qtd_swing, 2),
                        "Lucro/Prejuízo": round(lucro_swing, 2),
                    })
                    
                    custo_total -= (pm_estoque * qtd_swing)
                    qtd_atual -= qtd_swing

                    historico_auditoria.append({
                        "Data": data_dia.strftime("%d/%m/%Y"),
                        "Ticker": ticker,
                        "Operação": "Venda (Swing Trade)",
                        "Qtd Op": round(-qtd_swing, 6),
                        "Preço Op": round(pm_venda_swing, 4),
                        "Saldo Qtd": round(qtd_atual, 6),
                        "Custo Acumulado": round(custo_total, 2),
                        "PM Resultante": round(pm_estoque, 4)
                    })
                else:
                    # Venda sem estoque prévio (Short ou erro de dados)
                    detalhe_vendas.append({
                        "Ano": ano, "Mercado": mercado, "Ticker": ticker,
                        "Data Venda": data_dia.strftime("%d/%m/%Y"),
                        "Estratégia": "Swing Trade (Sem Estoque)",
                        "Qtd Vendida": round(qtd_swing, 6),
                        "Preço Médio Compra": "N/D",
                        "Preço Médio Venda": round(val_venda_dia/qtd_venda_dia, 4),
                        "Total Venda": round(val_venda_dia, 2),
                        "Lucro/Prejuízo": "N/D",
                    })

            # 3. Atualiza Estoque com sobras de Compra (Buy and Hold)
            qtd_sobra_compra = qtd_compra_dia - qtd_dt
            if qtd_sobra_compra > 0:
                pm_compra_dia = val_compra_dia / qtd_compra_dia
                qtd_atual += qtd_sobra_compra
                custo_total += (pm_compra_dia * qtd_sobra_compra)

                historico_auditoria.append({
                    "Data": data_dia.strftime("%d/%m/%Y"),
                    "Ticker": ticker,
                    "Operação": "Compra",
                    "Qtd Op": round(qtd_sobra_compra, 6),
                    "Preço Op": round(pm_compra_dia, 4),
                    "Saldo Qtd": round(qtd_atual, 6),
                    "Custo Acumulado": round(custo_total, 2),
                    "PM Resultante": round(custo_total/qtd_atual, 4)
                })

        # Grava posição ao final do último ano com operações desse ticker
        if ano_anterior is not None:
            _snapshot(ano_anterior)

        pm_atual = (custo_total / qtd_atual) if qtd_atual > 0 else 0.0
        resumo_linhas.append({
            "Mercado":         mercado,
            "Ticker":          ticker,
            "Qtd em Carteira": round(qtd_atual, 6),
            "Custo Total":     round(custo_total, 2),
            "Preço Médio":     round(pm_atual, 4),
        })

    return (
        pd.DataFrame(resumo_linhas),
        pd.DataFrame(detalhe_vendas),
        pd.DataFrame(posicoes_por_ano),
        pd.DataFrame(historico_auditoria),
    )


def calcula_impostos(df_vendas: pd.DataFrame):
    """
    Calcula o IR devido por mês, considerando:
    - Swing Trade Ações (Nacional): Isento se vendas totais no mês < R$ 20.000.
    - Day Trade: 20% (sem isenção).
    - FIIs: Alíquota de 20%.
    - Outros (ETF, BDR, Internacional): Alíquota de 15%.
    """
    if df_vendas.empty:
        return pd.DataFrame()

    df = df_vendas.copy()
    df["Lucro/Prejuízo"] = pd.to_numeric(df["Lucro/Prejuízo"], errors="coerce").fillna(0)
    df["Total Venda"] = pd.to_numeric(df["Total Venda"], errors="coerce").fillna(0)
    
    # Extrai mês/ano para agrupamento
    df["Data Venda DT"] = pd.to_datetime(df["Data Venda"], dayfirst=True)
    df["MesAno"] = df["Data Venda DT"].dt.strftime("%Y-%m")

    impostos = []

    for (mes_ano, mercado, estrategia), grupo in df.groupby(["MesAno", "Mercado", "Estratégia"]):
        total_vendas_mes = grupo["Total Venda"].sum()
        lucro_total_mes = grupo["Lucro/Prejuízo"].sum()
        
        aliquota = 0.15
        isento = False

        if estrategia == "Day Trade":
            aliquota = 0.20
        elif mercado == "Nacional":
            # Regra de isenção 20k para Swing Trade em Ações
            vendas_swing_mes = df[(df["MesAno"] == mes_ano) & (df["Mercado"] == "Nacional") & (df["Estratégia"] == "Swing Trade")]["Total Venda"].sum()
            if vendas_swing_mes <= 20000:
                isento = True
        
        if mercado == "FII":
            aliquota = 0.20
            isento = False

        ir_devido = 0.0
        if not isento and lucro_total_mes > 0:
            ir_devido = lucro_total_mes * aliquota

        impostos.append({
            "Mês/Ano": mes_ano,
            "Mercado": mercado,
            "Estratégia": estrategia,
            "Total Vendas": round(total_vendas_mes, 2),
            "Lucro/Prejuízo": round(lucro_total_mes, 2),
            "Status": "Isento" if isento else "Tributado",
            "IR a Pagar (DARF)": round(ir_devido, 2)
        })

    return pd.DataFrame(impostos)


# ── MAIN ─────────────────────────────────────────────────────────────────────
def format_brl(val):
    return f"R$ {val:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

def lucro_num(series) -> float:
    return series.apply(lambda x: x if isinstance(x, (int, float)) else 0).sum()

st.set_page_config(page_title="Calculadora IR - Seven Biz", layout="wide")
st.title("📊 Calculadora de IR")
st.markdown("Faça o upload dos seus arquivos de negociação para gerar o relatório de Imposto de Renda.")

with st.sidebar:
    st.header("Upload de Arquivos")
    file_nacional = st.file_uploader("Arquivo Nacional (B3)", type=["xlsx"])
    file_internacional = st.file_uploader("Arquivo Internacional", type=["xlsx", "txt", "tsv"])
    file_status = st.file_uploader("Arquivo Status Invest", type=["xlsx"])
    
    btn_calcular = st.button("Calcular Resultados", type="primary")

if btn_calcular:
    frames = []
    if file_nacional:
        frames.append(carrega_nacional(file_nacional))
    if file_internacional:
        frames.append(carrega_internacional(file_internacional))
    if file_status:
        frames.append(carrega_status_invest(file_status))

    if not frames:
        st.info("Aguardando upload de arquivos para iniciar o cálculo.")
    else:
        df_total = pd.concat(frames, ignore_index=True)
        
        # DEDUPLICAÇÃO: Evita contar a mesma operação duas vezes se o usuário 
        # subir arquivos sobrepostos (ex: B3 e Status Invest juntos)
        total_antes = len(df_total)
        df_total = df_total.drop_duplicates(subset=["Data", "Ticker", "Tipo", "Qtd", "Preco"])
        total_depois = len(df_total)
        
        if total_antes > total_depois:
            st.sidebar.warning(f"Foram removidas {total_antes - total_depois} operações duplicadas encontradas nos arquivos.")

        # Aqui você usaria as funções do motor para calcular
        df_resumo, df_vendas, df_posicoes, df_auditoria = calcula(df_total) # Mantendo a original por compatibilidade
        
        # Integração: Salva dados para o outro projeto
        ir_engine.salvar_para_financas(df_resumo)

        df_resumo   = df_resumo.sort_values(["Mercado", "Ticker"])
        df_vendas   = df_vendas.sort_values(["Ano", "Mercado", "Ticker", "Data Venda"])
        df_posicoes = df_posicoes.sort_values(["Ano", "Mercado", "Ticker"])
        df_impostos = calcula_impostos(df_vendas)

        # ── Exibição no Streamlit ────────────────────────────────────────────
        tab_resumo, tab_impostos, tab_detalhes, tab_auditoria = st.tabs(["💰 Buy and Hold", "📉 Impostos & DARF", "📜 Vendas", "🔍 Auditoria PM"])

        with tab_resumo:
            col1, col2, col3 = st.columns(3)
            total_investido = df_resumo["Custo Total"].sum()
            col1.metric("Patrimônio Alocado (Custo)", format_brl(total_investido))
            col2.metric("Ativos em Carteira", len(df_resumo[df_resumo["Qtd em Carteira"] > 0]))
            col3.metric("Mercados", df_resumo["Mercado"].nunique())

            st.subheader("Posição Atual Detalhada")
            st.dataframe(df_resumo, use_container_width=True, hide_index=True)

        with tab_impostos:
            st.subheader("Resumo para Pagamento de DARF")
            if not df_impostos.empty:
                st.markdown("""
                    **Por que meu lucro pode parecer diferente do esperado?**
                    1. **Preço Médio:** O lucro é calculado sobre a média de *todas* as suas compras históricas, não apenas a última.
                    2. **Day Trade:** Se você vendeu e comprou o mesmo ativo no **mesmo dia**, a Receita Federal ignora seu histórico e calcula o lucro apenas entre os preços daquele dia.
                    3. **Custos:** Certifique-se de que os valores nos arquivos já incluem taxas da bolsa.
                """)
                
                col_ir1, col_ir2, col_ir3 = st.columns(3)
                ir_total = df_impostos["IR a Pagar (DARF)"].sum()
                lucro_dt = df_impostos[df_impostos["Estratégia"] == "Day Trade"]["Lucro/Prejuízo"].sum()
                lucro_st = df_impostos[df_impostos["Estratégia"] == "Swing Trade"]["Lucro/Prejuízo"].sum()

                col_ir1.metric("Total IR a Pagar", format_brl(ir_total))
                col_ir2.metric("Lucro Day Trade (Total)", format_brl(lucro_dt))
                col_ir3.metric("Lucro Swing Trade (Total)", format_brl(lucro_st))

                if ir_total > 0:
                    st.error(f"⚠️ Atenção: Você possui {format_brl(ir_total)} de IR devido acumulado.")
                
                # Alerta sobre vendas sem estoque (Geralmente a causa de erros)
                vendas_sem_estoque = df_vendas[df_vendas["Estratégia"].str.contains("Sem Estoque", na=False)]
                if not vendas_sem_estoque.empty:
                    st.warning(f"🚨 Detectamos {len(vendas_sem_estoque)} vendas de ativos que não tinham compra registrada antes. " 
                               "Isso distorce o lucro. Verifique se você subiu todos os anos de operação.")

                # Mini resumo por estratégia
                st.write("### Detalhamento Mensal")
                st.dataframe(df_impostos, use_container_width=True, hide_index=True)
                
                st.info("""
                    💡 **Regras Aplicadas:**
                    - **Day Trade:** 20% de IR (sem isenção).
                    - **Swing Trade (Ações):** 15% de IR (isento até 20k de vendas/mês).
                    - **FIIs:** 20% de IR (sem isenção).
                """)
            else:
                st.write("Nenhuma venda realizada no período.")

        with tab_detalhes:
            if not df_vendas.empty:
                for ano, grupo_ano in df_vendas.groupby("Ano", sort=False):
                    lucro = lucro_num(grupo_ano['Lucro/Prejuízo'])
                    st.subheader(f"Vendas em {ano}")
                    st.write(f"Lucro Realizado no Ano: **{format_brl(lucro)}**")
                    st.dataframe(grupo_ano.drop(columns=["Ano"]), use_container_width=True, hide_index=True)
            else:
                st.write("Sem histórico de vendas.")

        with tab_auditoria:
            st.subheader("Memória de Cálculo do Preço Médio")
            ticker_filter = st.selectbox("Selecione um Ticker para auditar:", ["Todos"] + list(df_auditoria["Ticker"].unique()))
            
            df_view = df_auditoria if ticker_filter == "Todos" else df_auditoria[df_auditoria["Ticker"] == ticker_filter]
            st.dataframe(df_view, use_container_width=True, hide_index=True)
            st.info("""
                Nesta tabela, você vê exatamente como cada operação afetou seu saldo e seu preço médio. 
                Se o lucro de uma venda parece errado, verifique se o **PM Resultante** da linha anterior está correto.
            """)

        # ── Geração do Excel para Download ───────────────────────────────────
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            df_resumo.to_excel(writer, sheet_name="Carteira Atual", index=False)

            anos_vendas   = set(df_vendas["Ano"].unique()) if not df_vendas.empty else set()
            anos_posicoes = set(df_posicoes["Ano"].unique()) if not df_posicoes.empty else set()
            anos = sorted(anos_vendas | anos_posicoes)

            for ano in anos:
                if ano in anos_vendas:
                    grupo_vendas = df_vendas[df_vendas["Ano"] == ano].drop(columns=["Ano"])
                    grupo_vendas.to_excel(writer, sheet_name=f"Vendas {ano}", index=False)

                posicao_ano = df_posicoes[df_posicoes["Ano"] == ano].drop(columns=["Ano"])
                
                if ano in anos_vendas:
                    gv = df_vendas[df_vendas["Ano"] == ano]
                    totais = (
                        gv[gv["Lucro/Prejuízo"] != "N/D"]
                        .assign(lp=lambda d: pd.to_numeric(d["Lucro/Prejuízo"]))
                        .groupby(["Mercado", "Ticker"])
                        .agg(Total_Vendido=("Total Venda", "sum"), Lucro_Prejuizo=("lp", "sum"))
                        .reset_index()
                        .rename(columns={"Total_Vendido": "Total Vendido no Ano", "Lucro_Prejuizo": "Lucro/Prejuízo no Ano"})
                    )
                    resumo_ano = posicao_ano.merge(totais, on=["Mercado", "Ticker"], how="left")
                else:
                    resumo_ano = posicao_ano.copy()
                
                resumo_ano.to_excel(writer, sheet_name=f"Resumo {ano}", index=False)

            if not df_vendas.empty:
                df_vendas.to_excel(writer, sheet_name="Todas as Vendas", index=False)
            df_auditoria.to_excel(writer, sheet_name="Auditoria Preço Médio", index=False)
            if not df_impostos.empty:
                df_impostos.to_excel(writer, sheet_name="Impostos e DARF", index=False)

        st.sidebar.success("Processamento concluído!")
        st.sidebar.download_button(
            label="💾 Baixar Resultado Excel",
            data=output.getvalue(),
            file_name="resultado_ir.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
