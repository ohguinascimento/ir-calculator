import os
import io
import pandas as pd
from flask import Flask, request, jsonify, render_template, send_file
from dotenv import load_dotenv

from services.parser import ler_xlsx
from services.calculos import consolidar_carteira
from services.calculo_ir import carrega_status_invest, carrega_nacional, calcula

load_dotenv()
app = Flask(__name__)
# Nao precisa configurar UPLOAD_FOLDER porque manteremos o arquivo em memoria ou tmp

@app.route('/', methods=['GET'])
def index():
    return render_template('index.html')

@app.route('/api/upload', methods=['POST'])
def upload():
    # Verifica se a requisicao tem a parte do arquivo
    if 'file' not in request.files:
         return jsonify({"error": "Nenhum arquivo enviado"}), 400

    file = request.files['file']

    if file.filename == '':
         return jsonify({"error": "Nenhum arquivo selecionado"}), 400

    if not file.filename.endswith('.xlsx'):
         return jsonify({"error": "Formato invalido. Apenas .xlsx e permitido"}), 400

    try:
         df = ler_xlsx(file)
         dados = consolidar_carteira(df)
         return jsonify(dados)
    except Exception as e:
         return jsonify({"error": str(e)}), 500

@app.route('/api/export/xlsx', methods=['POST'])
def export_xlsx():
    if 'file' not in request.files:
         return jsonify({"error": "Nenhum arquivo enviado"}), 400

    file = request.files['file']
    
    try:
         # Precisamos carregar usando a estrutura de leitura do seven_biz
         # Vamos tentar identificar se e Status Invest ou B3 normal (Nacional)
         df_raw = pd.read_excel(file)
         
         if "Categoria" in df_raw.columns:
             # E do Status Invest
             file.seek(0)
             df_processado = carrega_status_invest(file)
         else:
             file.seek(0)
             df_processado = carrega_nacional(file)
             
         df_resumo, df_vendas, df_posicoes = calcula(df_processado)

         df_resumo   = df_resumo.sort_values(["Mercado", "Ticker"])
         df_vendas   = df_vendas.sort_values(["Ano", "Mercado", "Ticker", "Data Venda"])
         df_posicoes = df_posicoes.sort_values(["Ano", "Mercado", "Ticker"])

         output = io.BytesIO()
         with pd.ExcelWriter(output, engine='openpyxl') as writer:
             df_resumo.to_excel(writer, sheet_name="Carteira Atual", index=False)
             
             anos_vendas   = set(df_vendas["Ano"].unique()) if not df_vendas.empty else set()
             anos_posicoes = set(df_posicoes["Ano"].unique()) if not df_posicoes.empty else set()
             anos = sorted(anos_vendas | anos_posicoes)
             
             for ano in anos:
                 if ano in anos_vendas:
                     grupo_vendas = df_vendas[df_vendas["Ano"] == ano].drop(columns=["Ano"])
                     grupo_vendas.to_excel(writer, sheet_name=f"Vendas {ano}", index=False)
                     
                 posicao_ano = (
                     df_posicoes[df_posicoes["Ano"] == ano]
                     .drop(columns=["Ano"])
                     .sort_values(["Mercado", "Ticker"])
                 )
                 
                 if ano in anos_vendas:
                     gv = df_vendas[df_vendas["Ano"] == ano]
                     totais = (
                         gv[gv["Lucro/Prejuízo"] != "N/D"]
                         .assign(lp=lambda d: pd.to_numeric(d["Lucro/Prejuízo"]))
                         .groupby(["Mercado", "Ticker"])
                         .agg(Total_Vendido=("Total Venda", "sum"),
                              Total_Resultado=("lp", "sum"))
                         .reset_index()
                         .rename(columns={"Total_Resultado": "L/P Realizado"})
                     )
                     df_merged = pd.merge(posicao_ano, totais, on=["Mercado", "Ticker"], how="outer")
                 else:
                     df_merged = posicao_ano.copy()

                 df_merged.fillna(0.0, inplace=True)
                 df_merged.to_excel(writer, sheet_name=f"Carteira {ano}", index=False)
                 
         output.seek(0)
         
         return send_file(
             output,
             as_attachment=True,
             download_name="carteira_ir.xlsx",
             mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
         )
         
    except Exception as e:
         return jsonify({"error": str(e)}), 500

@app.route('/api/health', methods=['GET'])
def health():
    return jsonify({"status": "ok"}), 200

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
