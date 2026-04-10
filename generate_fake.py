
import openpyxl
import random
import traceback

wb = openpyxl.load_workbook('exemplo_b3_fake.xlsx')
ws = wb.active

fake_tickers = [
    'WEGE3', 'PETR4', 'VALE3', 'BBAS3', 'ITUB4',
    'HGLG11', 'MXRF11', 'KNRI11', 'XPLG11', 'VISC11',
    'BOVA11', 'IVVB11', 'HASH11', 'SMAL11',
    'AAPL34', 'MSFT34', 'AMZO34', 'TSLA', 'GOOGL',
    'Tesouro Selic 2029', 'Tesouro IPCA+ 2035', 'Tesouro Prefixado 2027'
]

ticker_map = {}
header = [str(cell.value).strip() if cell.value else '' for cell in ws[1]]

idx_ticker = header.index('Código de Negociação')
idx_qtd = header.index('Quantidade')
idx_preco = header.index('Preço')
idx_valor = header.index('Valor')

for row in ws.iter_rows(min_row=2):
    cell_ticker = row[idx_ticker]
    cell_qtd = row[idx_qtd]
    cell_preco = row[idx_preco]
    cell_valor = row[idx_valor]
    
    if not cell_ticker.value:
        continue
    
    t = cell_ticker.value
    if t not in ticker_map:
        ticker_map[t] = random.choice(fake_tickers)
    
    cell_ticker.value = ticker_map[t]
    
    try:
        cq_val = cell_qtd.value if cell_qtd.value is not None else 0
        cp_val = cell_preco.value if cell_preco.value is not None else 0
        
        if isinstance(cq_val, str): cq_val = float(cq_val.replace(',', '.'))
        if isinstance(cp_val, str): cp_val = float(cp_val.replace(',', '.'))
        
        current_qtd = float(cq_val)
        current_preco = float(cp_val)
        
        new_qtd = int(current_qtd * random.uniform(0.5, 2.0))
        if new_qtd == 0: new_qtd = 1
        
        new_preco = round(current_preco * random.uniform(0.5, 1.5), 2)
        
        cell_qtd.value = new_qtd
        cell_preco.value = new_preco
        cell_valor.value = new_qtd * new_preco
    except Exception as e:
        pass

wb.save('exemplo_b3_fake_completo.xlsx')

