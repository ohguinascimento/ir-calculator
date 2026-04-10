const themeToggle = document.getElementById('theme-toggle');
if (themeToggle) {
    themeToggle.addEventListener('click', () => {
        const html = document.documentElement;
        html.setAttribute('data-theme', html.getAttribute('data-theme') === 'dark' ? 'light' : 'dark');
    });
}

const dropzone = document.getElementById('dropzone');
const fileInput = document.getElementById('fileInput');

if (dropzone && fileInput) {
    dropzone.addEventListener('click', () => fileInput.click());

    ['dragenter', 'dragover'].forEach(eventName => {
        dropzone.addEventListener(eventName, e => {
            e.preventDefault();
            e.stopPropagation();
            dropzone.style.borderColor = 'var(--primary)';
        });
    });

    ['dragleave', 'drop'].forEach(eventName => {
        dropzone.addEventListener(eventName, e => {
            e.preventDefault();
            e.stopPropagation();
            dropzone.style.borderColor = 'var(--border)';
        });
    });

    dropzone.addEventListener('drop', e => {
        const dt = e.dataTransfer;
        const files = dt.files;
        if (files.length) handleFile(files[0]);
    });

    fileInput.addEventListener('change', e => {
        if (e.target.files.length) handleFile(e.target.files[0]);
    });
}

let chartAtivosInstance = null;
let chartTiposInstance = null;
let currentData = null; 

document.addEventListener("DOMContentLoaded", () => {
    const saved = localStorage.getItem("openB3Data");
    if(saved) {
        try {
            currentData = JSON.parse(saved);
            renderDashboard(currentData);
        } catch(e) {
            console.error("Error loading mock data from local storage.", e);
        }
    }
});

let lastFile = null;

const btnExport = document.getElementById("btn-export");
if(btnExport) {
    btnExport.addEventListener("click", async () => {
        if(!lastFile && !document.getElementById('fileInput').files.length) {
             alert('Voce precisa fazer upload da planilha primeiro.');
             return;
        }
        
        const f = lastFile || document.getElementById('fileInput').files[0];
        const formData = new FormData();
        formData.append('file', f);
        
        const res = await fetch("/api/export/xlsx", {
            method: "POST",
            body: formData
        });
        
        if(res.ok) {
            const blob = await res.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = "carteira_ir.xlsx";
            document.body.appendChild(a);
            a.click();
            a.remove();
        } else {
            alert("Erro ao exportar");
        }
    });
}

window.sortSegment = function(segIndex, colField) {
    if(!currentData) return;
    const seg = currentData.tabela_por_segmento[segIndex];
    if(!seg.sortOrder) seg.sortOrder = {};
    
    const asc = seg.sortOrder[colField] === 'asc' ? false : true;
    seg.sortOrder[colField] = asc ? 'asc' : 'desc';
    
    seg.ativos.sort((a, b) => {
        let valA = a[colField];
        let valB = b[colField];
        if (typeof valA === 'string') valA = valA.toLowerCase();
        if (typeof valB === 'string') valB = valB.toLowerCase();
        
        if (valA < valB) return asc ? -1 : 1;
        if (valA > valB) return asc ? 1 : -1;
        return 0;
    });
    
    renderSegmentation(currentData);
};

async function handleFile(file) {
    if (!file.name.endsWith('.xlsx')) {
        alert('Apenas arquivos .xlsx são permitidos.');
        return;
    }

    lastFile = file;

    document.getElementById('loading').classList.remove('hidden');
    document.getElementById('dashboard').classList.add('hidden');

    const formData = new FormData();
    formData.append('file', file);

    try {
        const res = await fetch('/api/upload', {
            method: 'POST',
            body: formData
        });

        if (!res.ok) {
            const err = await res.json();
            throw new Error(err.error || 'Erro no upload');
        }

        const data = await res.json();
        
        // 2 - Initial sort by percent variation
        if(data && data.tabela_por_segmento) {
            data.tabela_por_segmento.forEach(seg => {
                seg.ativos.sort((a,b) => b.variacao_percentual - a.variacao_percentual);
            });
        }
        
        currentData = data;
        localStorage.setItem("openB3Data", JSON.stringify(currentData));
        
        renderDashboard(data);

    } catch (err) {
        alert('Erro: ' + err.message);
    } finally {
        document.getElementById('loading').classList.add('hidden');
    }
}

function formatCurrency(val) {
    return new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(val);
}

function getColorClass(val) {
    if (val > 0) return 'color-up';
    if (val < 0) return 'color-down';
    return '';
}

function getArrow(val) {
    if (val > 0) return '↑ ';
    if (val < 0) return '↓ ';
    return '';
}

function renderDashboard(data) {
    document.getElementById('dashboard').classList.remove('hidden');

    document.getElementById('kpi-total').innerText = formatCurrency(data.total);
    document.getElementById('kpi-ativos').innerText = data.ativos.length;

    renderCharts(data);
    renderSegmentation(data);
}

function renderCharts(data) {
    const ctxAtivos = document.getElementById('chartAtivos').getContext('2d');
    if (chartAtivosInstance) chartAtivosInstance.destroy();
    
    chartAtivosInstance = new Chart(ctxAtivos, {
        type: 'pie',
        data: {
            labels: data.ativos,
            datasets: [{
                data: data.valores,
                backgroundColor: ['#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#ec4899', '#14b8a6', '#f97316']
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                title: { display: true, text: 'Alocação por Ativo', color: '#9ca3af' },
                legend: { position: 'right', labels: { color: '#9ca3af' } }
            }
        }
    });

    const ctxTipos = document.getElementById('chartTipos').getContext('2d');
    if (chartTiposInstance) chartTiposInstance.destroy();
    
    chartTiposInstance = new Chart(ctxTipos, {
        type: 'doughnut',
        data: {
            labels: data.tipos.labels,
            datasets: [{
                data: data.tipos.valores,
                backgroundColor: ['#6366f1', '#14b8a6', '#f43f5e', '#eab308']
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                title: { display: true, text: 'Alocação por Tipo', color: '#9ca3af' },
                legend: { position: 'right', labels: { color: '#9ca3af' } }
            }
        }
    });
}

function sortSegment(segIndex, colField) {
    // Definida no topo globalmente: window.sortSegment
}

function renderSegmentation(data) {
    const container = document.getElementById('accordion-container');
    container.innerHTML = '';
    
    data.tabela_por_segmento.forEach((seg, segIndex) => {
        const item = document.createElement('div');
        item.className = 'accordion-item';
        
        let barColor = window.getComputedStyle(document.body).getPropertyValue('--primary') || '#3b82f6';
        if(seg.nome === 'AÇÕES') barColor = '#ef4444';
        if(seg.nome === 'FIIS') barColor = '#3b82f6';
        if(seg.nome === 'TESOURO') barColor = '#eab308';
        if(seg.nome === 'ETF') barColor = '#8b5cf6';
        if(seg.nome === 'STOCKS') barColor = '#ec4899';
        
        // 7 - Custom Accordion Header based on Status Invest
        const header = document.createElement('div');
        header.className = 'accordion-header custom-accordion';
        header.style.display = 'grid';
        header.style.gridTemplateColumns = 'repeat(auto-fit, minmax(180px, 1fr))';
        header.style.gap = '15px';
        header.style.alignItems = 'center';
        header.style.width = '100%';
        header.style.padding = '15px';
        
        const c1 = `
           <div style="display:flex; align-items:center; gap: 10px;">
              <span class="accordion-icon" style="transform: rotate(0deg); cursor: pointer; flex-shrink: 0;">▼</span>
              <div>
                  <div style="font-weight: bold; color: ${barColor}; font-size: 1.05rem;">${seg.nome}</div>
                  <div style="font-size: 0.8rem; color: var(--text-muted);">${seg.ativos.length} ATIVOS</div>
              </div>
           </div>
        `;
        
        const c2 = `
           <div>
              <div style="font-size: 0.8rem; color: var(--text-muted);">HOJE</div>
              <div style="font-weight: bold; font-size: 0.95rem; white-space: nowrap;">
                <span class="${getColorClass(seg.total_hoje_rs)}">${getArrow(seg.total_hoje_rs)}${formatCurrency(seg.total_hoje_rs)}</span>
                <span class="${getColorClass(seg.total_hoje_percentual)}" style="margin-left: 5px;">${seg.total_hoje_percentual.toFixed(2)}%</span>
              </div>
           </div>
        `;
        
        const c3 = `
           <div>
              <div style="font-size: 0.8rem; color: var(--text-muted);">TOTAL</div>
              <div style="font-weight: bold; font-size: 0.95rem; white-space: nowrap;">
                <span class="${getColorClass(seg.total_variacao_rs)}">${getArrow(seg.total_variacao_rs)}${formatCurrency(seg.total_variacao_rs)}</span>
                <span class="${getColorClass(seg.total_variacao_percentual)}" style="margin-left: 5px;">${seg.total_variacao_percentual.toFixed(2)}%</span>
              </div>
           </div>
        `;
        
        const c4 = `
           <div style="padding-right: 24px;">
              <div style="display: flex; justify-content: space-between; align-items: center; font-weight:bold; font-size: 1rem; gap: 10px; flex-wrap: wrap;">
                  <span style="color: ${barColor};">${seg.alocacao_percentual.toFixed(2)}%</span>
                  <span style="color: var(--text); word-break: break-all;">${formatCurrency(seg.total_patrimonio)}</span>
              </div>
              <div style="width: 100%; height: 4px; background: rgba(255,255,255,0.1); margin-top: 5px; border-radius: 2px;">
                 <div style="width: ${seg.alocacao_percentual}%; height: 100%; background-color: ${barColor}; border-radius: 2px;"></div>
              </div>
           </div>
        `;
        
        header.innerHTML = c1 + c2 + c3 + c4;
        
        header.addEventListener('click', (e) => {
            item.classList.toggle('active');
            const icon = header.querySelector('.accordion-icon');
            if (item.classList.contains('active')) {
                icon.style.transform = 'rotate(-180deg)';
                body.style.display = 'block';
            } else {
                icon.style.transform = 'rotate(0deg)';
                body.style.display = 'none';
            }
        });

        const body = document.createElement('div');
        body.className = 'accordion-body table-container';
        body.style.display = 'none'; // inicialmente fechado

        let rows = '';
        seg.ativos.forEach(ativo => {
            const variacaoRsStr = formatCurrency(ativo.variacao_rs);
            const variacaoPercStr = ativo.variacao_percentual.toFixed(2) + '%';
            
            rows += `
                <tr>
                    <td><strong>${ativo.ativo}</strong></td>
                    <td>${ativo.quantidade}</td>
                    <td>${formatCurrency(ativo.preco_medio)}</td>
                    <td>${formatCurrency(ativo.preco_atual)}</td>
                    <td>${formatCurrency(ativo.valor_patrimonio)}</td>
                    <td class="${getColorClass(ativo.variacao_rs)}">${variacaoRsStr}</td>
                    <td class="${getColorClass(ativo.variacao_percentual)}">${variacaoPercStr}</td>
                    <td>${ativo.percentual.toFixed(2)}%</td>
                </tr>
            `;
        });

        body.innerHTML = `
            <table class="sortable-table">
                <thead>
                    <tr>
                        <th style="cursor:pointer;" onclick="sortSegment(${segIndex}, 'ativo')">Ativo ↕</th>
                        <th style="cursor:pointer;" onclick="sortSegment(${segIndex}, 'quantidade')">Qtd ↕</th>
                        <th style="cursor:pointer;" onclick="sortSegment(${segIndex}, 'preco_medio')">Preço Médio ↕</th>
                        <th style="cursor:pointer;" onclick="sortSegment(${segIndex}, 'preco_atual')">Preço Atual ↕</th>
                        <th style="cursor:pointer;" onclick="sortSegment(${segIndex}, 'valor_patrimonio')">Patrimônio Atual ↕</th>
                        <th style="cursor:pointer;" onclick="sortSegment(${segIndex}, 'variacao_rs')">Diferença R$ ↕</th>
                        <th style="cursor:pointer;" onclick="sortSegment(${segIndex}, 'variacao_percentual')">Variação % ↕</th>
                        <th style="cursor:pointer;" onclick="sortSegment(${segIndex}, 'percentual')">Alocação (Custo) ↕</th>
                    </tr>
                </thead>
                <tbody>
                    ${rows}
                </tbody>
            </table>
        `;
        
        item.appendChild(header);
        item.appendChild(body);
        container.appendChild(item);
    });
}
