import os
import datetime
import b3cotahist
import pandas as pd
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

_b3_cache = {}

def get_latest_b3_df():
    today = datetime.date.today()
    
    if "df" in _b3_cache and "date" in _b3_cache:
        # Re-usa cache se for o mesmo dia
        if _b3_cache["date"] == today:
            return _b3_cache["df"]
            
    df = None
    # Buscar os ultimos pregaoes disponiveis (voltar ate 10 dias)
    for i in range(1, 10):
        test_date = today - datetime.timedelta(days=i)
        # Nao baixar fds
        if test_date.weekday() >= 5:
            continue
            
        try:
            df_test = b3cotahist.get(test_date, raise_ssl_error=False)
            if df_test is not None and not df_test.empty:
                # Prepara o df: Remove espacos dos tickers no cache
                df_test['CODIGO_DE_NEGOCIACAO'] = df_test['CODIGO_DE_NEGOCIACAO'].astype(str).str.strip()
                df = df_test
                _b3_cache["df"] = df
                _b3_cache["date"] = today
                print(f"B3 COTAHIST gerado com sucesso: {test_date}")
                break
        except Exception as e:
            continue
            
    return df

def fetch_current_price(ticker: str) -> dict:
    """Busca o preco do ticker do ultimo pregao contido no arquivo COTAHIST gerado em cache."""
    result = {
        "ticker": ticker,
        "price": None,
        "variation_percent": None,
        "variation_value": None
    }
    
    df = get_latest_b3_df()
    if df is None or df.empty:
        return result
        
    t = ticker.strip()
    match = df[df['CODIGO_DE_NEGOCIACAO'] == t]
    
    if not match.empty:
        row = match.iloc[0]
        # Pega a ultima (fechamento)
        price = float(row.get('PRECO_ULTIMO_NEGOCIO', 0))
        # Para ter nocao da variacao DIARIA, usaremos o preco de abertura pra diferenca
        # Ou se estivesse em cache o dia anterior daria pra ver.
        abertura = float(row.get('PRECO_DE_ABERTURA', price))
        
        var_val = 0.0
        var_pct = 0.0
        if abertura > 0:
            var_val = price - abertura
            var_pct = (var_val / abertura) * 100.0
            
        result["price"] = price
        result["variation_percent"] = var_pct
        result["variation_value"] = var_val
        
    return result

def fetch_all_tickers_prices(tickers: list) -> dict:
    """Busca concorrentemente (aqui sequencial em cache) os precos dos tickers via lib b3cotahist"""
    precos = {}
    
    df = get_latest_b3_df()
    
    for t in tickers:
        precos[t] = fetch_current_price(t)
            
    return precos
