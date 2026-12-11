import requests, os, threading
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QFrame, QPushButton, QTableWidget,
                             QTableWidgetItem, QHeaderView, QMessageBox,
                             QDateEdit, QLineEdit, QFileDialog, QTabWidget)
from PyQt6.QtCore import Qt, QDate, QTimer
from PyQt6.QtGui import QFont, QColor, QBrush

API_URL = "http://127.0.0.1:8000"

from ui.theme import get_tema as _gt
_T = _gt()
_BG = _T["bg_app"]; _CARD = _T["bg_card"]; _TXT = _T["text_main"]
_MUT = _T["text_muted"]; _PRI = _T["primary"]
_BOR = _T["border"]

def _p(v):
    return f"${float(v):,.0f}".replace(",", ".")

class ReportesScreen(QWidget):
    def __init__(self):
        super().__init__()
        self.periodo_actual = "hoy"
        self.setup_ui()
        self.cargar_datos()

    def setup_ui(self):
        self.setStyleSheet(f"background-color: {_BG}; color: {_TXT};")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.tabs = QTabWidget()
        self.tabs.setStyleSheet(f"""
            QTabWidget::pane {{ border: none; background: {_BG}; }}
            QTabBar::tab {{
                background: {_T['bg_card']}; color: {_MUT};
                font-size: 13px; font-weight: bold;
                padding: 10px 24px; border: none;
                border-bottom: 3px solid transparent;
            }}
            QTabBar::tab:selected {{
                color: {_TXT}; background: {_BG};
                border-bottom: 3px solid {_PRI};
            }}
            QTabBar::tab:hover {{ color: {_TXT}; }}
        """)
        outer.addWidget(self.tabs)

        self.tabs.addTab(self._build_tab_ventas(),        "📋 Ventas")
        self.tabs.addTab(self._build_tab_departamentos(), "🥩 Departamentos")
        self.tabs.addTab(self._build_tab_buscar(),        "🔍 Buscar Producto")
        self.tabs.addTab(self._build_tab_turnos(),        "📅 Turnos")

    # ── TAB 1: VENTAS ────────────────────────────────────────────────────────
    def _build_tab_ventas(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        header_top = QHBoxLayout()
        titulo = QLabel("📊 Auditoría de Ventas")
        titulo.setFont(QFont("Segoe UI", 20, QFont.Weight.Bold))
        titulo.setStyleSheet(f"color: {_TXT}; background: transparent;")
        header_top.addWidget(titulo)
        header_top.addStretch()

        _btn_per_ss = f"QPushButton {{ background: {_T['primary_light']}; color: {_PRI}; border-radius: 6px; font-size: 12px; font-weight: bold; border: 1.5px solid {_PRI}; }} QPushButton:hover {{ background: {_PRI}; color: white; }}"
        for texto, key in [("Hoy","hoy"),("Semana","semana"),("Mes","mes"),("Año","anio")]:
            btn = QPushButton(texto)
            btn.setFixedHeight(34); btn.setFixedWidth(70)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(_btn_per_ss)
            btn.clicked.connect(lambda _, k=key: self.cambiar_periodo(k))
            header_top.addWidget(btn)
        layout.addLayout(header_top)

        filtros_lay = QHBoxLayout()
        busqueda_frame = QFrame()
        busqueda_frame.setStyleSheet(f"background: {_CARD}; border-radius: 8px; border: 1.5px solid {_BOR};")
        bus_lay = QHBoxLayout(busqueda_frame)
        bus_lay.setContentsMargins(10, 5, 10, 5)
        bus_lay.addWidget(QLabel("🔍"))
        self.input_buscar = QLineEdit()
        self.input_buscar.setPlaceholderText("Buscar ticket por número...")
        self.input_buscar.setStyleSheet("background: transparent; border: none; min-width: 200px;")
        self.input_buscar.textChanged.connect(self.filtrar_tabla_local)
        bus_lay.addWidget(self.input_buscar)
        filtros_lay.addWidget(busqueda_frame)
        filtros_lay.addStretch()
        filtros_lay.addWidget(QLabel("Desde:"))
        self.fecha_desde = QDateEdit(QDate.currentDate().addDays(-7))
        self.fecha_desde.setCalendarPopup(True)
        filtros_lay.addWidget(self.fecha_desde)
        filtros_lay.addWidget(QLabel("Hasta:"))
        self.fecha_hasta = QDateEdit(QDate.currentDate())
        self.fecha_hasta.setCalendarPopup(True)
        filtros_lay.addWidget(self.fecha_hasta)
        btn_filtrar = QPushButton("Filtrar")
        btn_filtrar.setFixedSize(80, 34)
        btn_filtrar.setStyleSheet(f"QPushButton {{ background: {_PRI}; color: white; border-radius: 6px; font-weight: bold; }} QPushButton:hover {{ background: {_T['primary_hover']}; }}")
        btn_filtrar.clicked.connect(lambda: self.cambiar_periodo("rango"))
        filtros_lay.addWidget(btn_filtrar)
        btn_pdf = QPushButton("📄 PDF")
        btn_pdf.setFixedSize(80, 34)
        btn_pdf.setStyleSheet("QPushButton { background: #7c3aed; color: white; border-radius: 6px; font-weight: bold; } QPushButton:hover { background: #6d28d9; }")
        btn_pdf.clicked.connect(self._exportar_pdf)
        filtros_lay.addWidget(btn_pdf)
        layout.addLayout(filtros_lay)

        conteo_frame = QFrame()
        conteo_frame.setStyleSheet("background: #16213e; border-radius: 12px;")
        conteo_lay = QHBoxLayout(conteo_frame)
        self.card_total   = self.crear_mini_card("TOTAL PERÍODO", "$0", "#e94560")
        self.card_pc      = self.crear_mini_card("💻 MOSTRADOR",  "$0", "#3B82F6")
        self.card_celular = self.crear_mini_card("📱 CELULAR",    "$0", "#F59E0B")
        self.card_tickets = self.crear_mini_card("CANT. TICKETS", "0",  "#3498db")
        self.card_promedio= self.crear_mini_card("PROMEDIO",      "$0", "#27ae60")
        for c in [self.card_total, self.card_pc, self.card_celular, self.card_tickets, self.card_promedio]:
            conteo_lay.addWidget(c[0])
        layout.addWidget(conteo_frame)

        deptos_frame = QFrame()
        deptos_frame.setStyleSheet("background: #16213e; border-radius: 12px;")
        deptos_lay = QHBoxLayout(deptos_frame)
        deptos_lay.setContentsMargins(12, 8, 12, 8); deptos_lay.setSpacing(12)

        carne_card = QFrame()
        carne_card.setStyleSheet("background: #1a2744; border-left: 3px solid #e74c3c; border-radius: 8px;")
        carne_l = QVBoxLayout(carne_card); carne_l.setContentsMargins(12, 8, 12, 8)
        carne_l.addWidget(QLabel("🥩 CARNICERÍA", styleSheet="color: #e74c3c; font-size: 10px; font-weight: bold; background: transparent;"))
        self.lbl_carne_val  = QLabel("$0", styleSheet="color: white; font-size: 20px; font-weight: bold; background: transparent;")
        self.lbl_carne_comp = QLabel("",   styleSheet="color: #a0a0b0; font-size: 10px; background: transparent;")
        carne_l.addWidget(self.lbl_carne_val); carne_l.addWidget(self.lbl_carne_comp)

        fiamb_card = QFrame()
        fiamb_card.setStyleSheet("background: #1a2744; border-left: 3px solid #f39c12; border-radius: 8px;")
        fiamb_l = QVBoxLayout(fiamb_card); fiamb_l.setContentsMargins(12, 8, 12, 8)
        fiamb_l.addWidget(QLabel("🍖 FIAMBRERÍA", styleSheet="color: #f39c12; font-size: 10px; font-weight: bold; background: transparent;"))
        self.lbl_fiamb_val  = QLabel("$0", styleSheet="color: white; font-size: 20px; font-weight: bold; background: transparent;")
        self.lbl_fiamb_comp = QLabel("",   styleSheet="color: #a0a0b0; font-size: 10px; background: transparent;")
        fiamb_l.addWidget(self.lbl_fiamb_val); fiamb_l.addWidget(self.lbl_fiamb_comp)

        deptos_lay.addWidget(carne_card); deptos_lay.addWidget(fiamb_card); deptos_lay.addStretch()
        layout.addWidget(deptos_frame)

        metodos_lay = QHBoxLayout()
        self.cards_metodo = {}
        for nom, key, col in [("💵 Efectivo","efectivo","#27ae60"),("💳 Tarjeta","tarjeta","#3498db"),("📱 QR/MP","mercadopago_qr","#009ee3"),("🏦 Transf.","transferencia","#9b59b6")]:
            card = QFrame()
            card.setStyleSheet(f"background: #16213e; border-left: 3px solid {col}; border-radius: 8px;")
            l = QVBoxLayout(card)
            l.addWidget(QLabel(nom, styleSheet=f"color: {col}; font-size: 10px; font-weight: bold;"))
            lbl_v = QLabel("$0"); lbl_v.setStyleSheet(f"color: white; font-size: 14px; font-weight: bold;")
            l.addWidget(lbl_v)
            self.cards_metodo[key] = lbl_v
            metodos_lay.addWidget(card)
        layout.addLayout(metodos_lay)

        tablas_split = QHBoxLayout()
        ventas_vlay = QVBoxLayout()
        ventas_vlay.addWidget(QLabel("📜 HISTORIAL DETALLADO", styleSheet="color: #a0a0b0; font-size: 11px; font-weight: bold;"))
        self.tabla_ventas = QTableWidget()
        self.tabla_ventas.setColumnCount(5)
        self.tabla_ventas.setHorizontalHeaderLabels(["Ticket", "Total", "Método", "Origen", "Hora"])
        self.tabla_ventas.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tabla_ventas.setStyleSheet("background: #16213e; gridline-color: #0f3460; color: white;")
        ventas_vlay.addWidget(self.tabla_ventas)
        tablas_split.addLayout(ventas_vlay, 3)

        top_vlay = QVBoxLayout()
        top_header = QHBoxLayout()
        top_header.addWidget(QLabel("📦 PRODUCTOS VENDIDOS", styleSheet="color: #f39c12; font-size: 11px; font-weight: bold;"))
        top_header.addStretch()
        top_vlay.addLayout(top_header)
        prod_filtros = QHBoxLayout()
        prod_filtros.addWidget(QLabel("Desde:", styleSheet="color: #a0a0b0; font-size: 11px;"))
        self.prod_desde = QDateEdit(QDate.currentDate().addDays(-30))
        self.prod_desde.setCalendarPopup(True); self.prod_desde.setFixedHeight(28)
        self.prod_desde.setStyleSheet("background: #0f3460; border-radius: 4px; color: white; font-size: 11px; padding: 2px 4px;")
        prod_filtros.addWidget(self.prod_desde)
        prod_filtros.addWidget(QLabel("Hasta:", styleSheet="color: #a0a0b0; font-size: 11px;"))
        self.prod_hasta = QDateEdit(QDate.currentDate())
        self.prod_hasta.setCalendarPopup(True); self.prod_hasta.setFixedHeight(28)
        self.prod_hasta.setStyleSheet("background: #0f3460; border-radius: 4px; color: white; font-size: 11px; padding: 2px 4px;")
        prod_filtros.addWidget(self.prod_hasta)
        btn_prod = QPushButton("Filtrar")
        btn_prod.setFixedSize(60, 28)
        btn_prod.setStyleSheet("background: #e94560; border-radius: 4px; font-weight: bold; color: white; font-size: 11px;")
        btn_prod.clicked.connect(self.cargar_productos_por_fecha)
        prod_filtros.addWidget(btn_prod)
        top_vlay.addLayout(prod_filtros)
        self.tabla_top = QTableWidget()
        self.tabla_top.setColumnCount(4)
        self.tabla_top.setHorizontalHeaderLabels(["Producto", "Cant.", "Tickets", "Total $"])
        self.tabla_top.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tabla_top.setColumnWidth(1, 60); self.tabla_top.setColumnWidth(2, 60); self.tabla_top.setColumnWidth(3, 90)
        self.tabla_top.setStyleSheet("background: #16213e; color: white; gridline-color: #0f3460;")
        top_vlay.addWidget(self.tabla_top)
        self.lbl_prod_total = QLabel("")
        self.lbl_prod_total.setStyleSheet("color: #27ae60; font-size: 11px; font-weight: bold;")
        top_vlay.addWidget(self.lbl_prod_total)
        tablas_split.addLayout(top_vlay, 2)
        layout.addLayout(tablas_split)
        return w

    # ── TAB 2: DEPARTAMENTOS ─────────────────────────────────────────────────
    def _build_tab_departamentos(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        # Título + filtros en una sola fila
        header = QHBoxLayout()
        titulo = QLabel("🥩 Control de Departamentos")
        titulo.setFont(QFont("Segoe UI", 18, QFont.Weight.Bold))
        titulo.setStyleSheet(f"color: {_TXT};")
        header.addWidget(titulo)
        header.addStretch()

        _lbl_ss = "color: #a0a0b0; font-size: 12px;"
        _dte_ss = "background: #0f3460; border-radius: 6px; color: white; font-size: 12px; padding: 3px 6px;"
        header.addWidget(QLabel("Desde:", styleSheet=_lbl_ss))
        self.dep_desde = QDateEdit(QDate.currentDate().addDays(-30))
        self.dep_desde.setCalendarPopup(True); self.dep_desde.setFixedHeight(34)
        self.dep_desde.setStyleSheet(_dte_ss)
        header.addWidget(self.dep_desde)
        header.addWidget(QLabel("Hasta:", styleSheet=_lbl_ss))
        self.dep_hasta = QDateEdit(QDate.currentDate())
        self.dep_hasta.setCalendarPopup(True); self.dep_hasta.setFixedHeight(34)
        self.dep_hasta.setStyleSheet(_dte_ss)
        header.addWidget(self.dep_hasta)
        btn_buscar = QPushButton("🔍 Buscar")
        btn_buscar.setFixedSize(100, 34)
        btn_buscar.setStyleSheet(f"QPushButton {{ background: {_PRI}; color: white; border-radius: 6px; font-weight: bold; font-size: 12px; }} QPushButton:hover {{ background: {_T['primary_hover']}; }}")
        btn_buscar.clicked.connect(self._cargar_dep_diario)
        header.addWidget(btn_buscar)

        btn_dep_pdf = QPushButton("📄 PDF")
        btn_dep_pdf.setFixedSize(80, 34)
        btn_dep_pdf.setStyleSheet("QPushButton { background: #7c3aed; color: white; border-radius: 6px; font-weight: bold; font-size: 12px; } QPushButton:hover { background: #6d28d9; }")
        btn_dep_pdf.clicked.connect(self._exportar_dep_pdf)
        header.addWidget(btn_dep_pdf)

        btn_dep_xls = QPushButton("📊 Excel")
        btn_dep_xls.setFixedSize(85, 34)
        btn_dep_xls.setStyleSheet("QPushButton { background: #15803d; color: white; border-radius: 6px; font-weight: bold; font-size: 12px; } QPushButton:hover { background: #166534; }")
        btn_dep_xls.clicked.connect(self._exportar_dep_excel)
        header.addWidget(btn_dep_xls)

        btn_dep_wa = QPushButton("📱 WhatsApp")
        btn_dep_wa.setFixedSize(110, 34)
        btn_dep_wa.setStyleSheet("QPushButton { background: #25d366; color: white; border-radius: 6px; font-weight: bold; font-size: 12px; } QPushButton:hover { background: #1ebe5d; }")
        btn_dep_wa.clicked.connect(self._enviar_dep_whatsapp)
        header.addWidget(btn_dep_wa)

        layout.addLayout(header)

        # Botones rápidos de período
        per_lay = QHBoxLayout()
        per_lay.setSpacing(8)
        _btn_ss = f"QPushButton {{ background: {_T['primary_light']}; color: {_PRI}; border-radius: 6px; font-size: 11px; font-weight: bold; border: 1.5px solid {_PRI}; padding: 4px 14px; }} QPushButton:hover {{ background: {_PRI}; color: white; }}"
        for texto, dias in [("Hoy", 0), ("7 días", 7), ("15 días", 15), ("Este mes", -1)]:
            btn = QPushButton(texto)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(_btn_ss)
            btn.clicked.connect(lambda _, d=dias: self._set_dep_periodo(d))
            per_lay.addWidget(btn)
        per_lay.addStretch()
        layout.addLayout(per_lay)

        # Cards de totales
        cards_lay = QHBoxLayout()
        cards_lay.setSpacing(16)

        carne_tot = QFrame()
        carne_tot.setStyleSheet("background: #1a2744; border-left: 4px solid #e74c3c; border-radius: 10px;")
        ct_l = QVBoxLayout(carne_tot); ct_l.setContentsMargins(20, 14, 20, 14)
        ct_l.addWidget(QLabel("🥩 CARNICERÍA — Total período", styleSheet="color: #e74c3c; font-size: 11px; font-weight: bold; background: transparent;"))
        self.dep_lbl_carne_tot = QLabel("$0")
        self.dep_lbl_carne_tot.setStyleSheet("color: white; font-size: 28px; font-weight: bold; background: transparent;")
        ct_l.addWidget(self.dep_lbl_carne_tot)

        fiamb_tot = QFrame()
        fiamb_tot.setStyleSheet("background: #1a2744; border-left: 4px solid #f39c12; border-radius: 10px;")
        ft_l = QVBoxLayout(fiamb_tot); ft_l.setContentsMargins(20, 14, 20, 14)
        ft_l.addWidget(QLabel("🍖 FIAMBRERÍA — Total período", styleSheet="color: #f39c12; font-size: 11px; font-weight: bold; background: transparent;"))
        self.dep_lbl_fiamb_tot = QLabel("$0")
        self.dep_lbl_fiamb_tot.setStyleSheet("color: white; font-size: 28px; font-weight: bold; background: transparent;")
        ft_l.addWidget(self.dep_lbl_fiamb_tot)

        total_dep = QFrame()
        total_dep.setStyleSheet("background: #1a2744; border-left: 4px solid #27ae60; border-radius: 10px;")
        td_l = QVBoxLayout(total_dep); td_l.setContentsMargins(20, 14, 20, 14)
        td_l.addWidget(QLabel("📊 TOTAL DEPARTAMENTOS", styleSheet="color: #27ae60; font-size: 11px; font-weight: bold; background: transparent;"))
        self.dep_lbl_total = QLabel("$0")
        self.dep_lbl_total.setStyleSheet("color: white; font-size: 28px; font-weight: bold; background: transparent;")
        td_l.addWidget(self.dep_lbl_total)

        cards_lay.addWidget(carne_tot); cards_lay.addWidget(fiamb_tot); cards_lay.addWidget(total_dep)
        layout.addLayout(cards_lay)

        # Tabla por día
        self.dep_tabla = QTableWidget()
        self.dep_tabla.setColumnCount(4)
        self.dep_tabla.setHorizontalHeaderLabels(["Fecha", "🥩 Carnicería", "🍖 Fiambrería", "Total día"])
        hdr = self.dep_tabla.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.dep_tabla.setStyleSheet("""
            QTableWidget { background: #16213e; gridline-color: #0f3460; color: white; border-radius: 8px; }
            QHeaderView::section { background: #0f3460; color: #a0a0b0; font-weight: bold; font-size: 11px; padding: 6px; border: none; }
            QTableWidget::item { padding: 6px; }
            QTableWidget::item:selected { background: #0f3460; }
        """)
        self.dep_tabla.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.dep_tabla.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.dep_tabla.setAlternatingRowColors(True)
        self.dep_tabla.setStyleSheet(self.dep_tabla.styleSheet() + "alternate-background-color: #1a2744;")
        layout.addWidget(self.dep_tabla)

        self.dep_lbl_info = QLabel("")
        self.dep_lbl_info.setStyleSheet("color: #a0a0b0; font-size: 11px;")
        layout.addWidget(self.dep_lbl_info)

        return w

    def _set_dep_periodo(self, dias):
        hoy = QDate.currentDate()
        if dias == 0:
            self.dep_desde.setDate(hoy)
        elif dias == -1:
            self.dep_desde.setDate(QDate(hoy.year(), hoy.month(), 1))
        else:
            self.dep_desde.setDate(hoy.addDays(-dias))
        self.dep_hasta.setDate(hoy)
        self._cargar_dep_diario()

    def _cargar_dep_diario(self):
        desde = self.dep_desde.date().toString("yyyy-MM-dd")
        hasta = self.dep_hasta.date().toString("yyyy-MM-dd")
        try:
            r = requests.get(f"{API_URL}/reportes/departamentos-diario",
                             params={"desde": f"{desde}T00:00:00", "hasta": f"{hasta}T23:59:59"},
                             timeout=30)
            if r.status_code == 200:
                self._aplicar_dep_diario(r.json())
            else:
                self.dep_tabla.setRowCount(0)
        except Exception as e:
            print(f"Error dep diario: {e}")

    def _aplicar_dep_diario(self, rows):
        total_carne = sum(float(x["carniceria"]) for x in rows)
        total_fiamb = sum(float(x["fiambreria"]) for x in rows)
        self.dep_lbl_carne_tot.setText(_p(total_carne))
        self.dep_lbl_fiamb_tot.setText(_p(total_fiamb))
        self.dep_lbl_total.setText(_p(total_carne + total_fiamb))

        self.dep_tabla.setRowCount(len(rows))
        for i, row in enumerate(rows):
            fecha_txt = row["fecha"]
            try:
                from datetime import date as _d
                fecha_txt = _d.fromisoformat(row["fecha"]).strftime("%d/%m/%Y")
            except Exception:
                pass
            carne_v = float(row["carniceria"])
            fiamb_v = float(row["fiambreria"])
            total_v = carne_v + fiamb_v

            self.dep_tabla.setItem(i, 0, QTableWidgetItem(fecha_txt))
            item_c = QTableWidgetItem(_p(carne_v))
            item_c.setForeground(QBrush(QColor("#e74c3c")))
            item_c.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.dep_tabla.setItem(i, 1, item_c)
            item_f = QTableWidgetItem(_p(fiamb_v))
            item_f.setForeground(QBrush(QColor("#f39c12")))
            item_f.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.dep_tabla.setItem(i, 2, item_f)
            item_t = QTableWidgetItem(_p(total_v))
            item_t.setForeground(QBrush(QColor("#27ae60")))
            item_t.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.dep_tabla.setItem(i, 3, item_t)

        dias_con_datos = len(rows)
        self.dep_lbl_info.setText(
            f"{dias_con_datos} días con ventas de departamentos  ·  "
            f"Prom. diario: {_p((total_carne + total_fiamb) / dias_con_datos) if dias_con_datos else '$0'}"
        )

    # ── LÓGICA TAB VENTAS ────────────────────────────────────────────────────
    def crear_mini_card(self, titulo, valor, color):
        card = QFrame()
        l = QVBoxLayout(card)
        t = QLabel(titulo, styleSheet="color: #a0a0b0; font-size: 10px;")
        v = QLabel(valor,  styleSheet=f"color: {color}; font-size: 24px; font-weight: bold;")
        l.addWidget(t); l.addWidget(v)
        return card, v

    def cambiar_periodo(self, periodo):
        self.periodo_actual = periodo
        self.cargar_datos()

    def filtrar_tabla_local(self):
        busqueda = self.input_buscar.text().lower()
        for i in range(self.tabla_ventas.rowCount()):
            num_ticket = self.tabla_ventas.item(i, 0).text().lower()
            self.tabla_ventas.setRowHidden(i, busqueda not in num_ticket)

    def cargar_datos(self):
        url = f"{API_URL}/reportes/{self.periodo_actual}"
        params = {}
        if self.periodo_actual == "rango":
            params = {
                "desde": self.fecha_desde.date().toString("yyyy-MM-dd"),
                "hasta": self.fecha_hasta.date().toString("yyyy-MM-dd")
            }
        def _fetch():
            try:
                r = requests.get(url, params=params, timeout=5)
                if r.status_code == 200:
                    d = r.json()
                    QTimer.singleShot(0, lambda: self._aplicar_datos(d))
            except Exception as e:
                print(f"Error en reportes: {e}")
        threading.Thread(target=_fetch, daemon=True).start()

    def _aplicar_datos(self, d):
        ventas = d.get("ventas", [])
        total_periodo = 0.0; total_pc = 0.0; total_celular = 0.0
        for v in ventas:
            monto = float(v.get("total", 0))
            total_periodo += monto
            if str(v.get("origen", "mostrador")).lower() == "celular":
                total_celular += monto
            else:
                total_pc += monto

        self.card_total[1].setText(_p(total_periodo))
        self.card_pc[1].setText(_p(total_pc))
        self.card_celular[1].setText(_p(total_celular))
        self.card_tickets[1].setText(str(len(ventas)))
        self.card_promedio[1].setText(_p(total_periodo / len(ventas) if ventas else 0))

        totales_metodo = {k: 0.0 for k in self.cards_metodo.keys()}
        self.tabla_ventas.setRowCount(len(ventas))
        for i, v in enumerate(ventas):
            self.tabla_ventas.setItem(i, 0, QTableWidgetItem(str(v["numero"])))
            self.tabla_ventas.setItem(i, 1, QTableWidgetItem(_p(float(v['total']))))
            m1 = v.get("metodo_pago", "efectivo")
            m2 = v.get("metodo_secundario")
            txt_metodo = m1.upper()
            if m2:
                txt_metodo = "MIXTO"
                monto2 = float(v.get("monto_secundario", 0))
                monto1 = float(v["total"]) - monto2
                if m1 in totales_metodo: totales_metodo[m1] += monto1
                if m2 in totales_metodo: totales_metodo[m2] += monto2
            else:
                if m1 in totales_metodo: totales_metodo[m1] += float(v["total"])
            self.tabla_ventas.setItem(i, 2, QTableWidgetItem(txt_metodo))
            origen = str(v.get("origen", "mostrador")).lower()
            if origen == "celular":
                item_o = QTableWidgetItem("📱 Celular")
                item_o.setForeground(QBrush(QColor("#F59E0B")))
            else:
                item_o = QTableWidgetItem("💻 Mostrador")
                item_o.setForeground(QBrush(QColor("#3B82F6")))
            self.tabla_ventas.setItem(i, 3, item_o)
            hora = v["fecha"].split("T")[1][:5] if "T" in v["fecha"] else v["fecha"][-8:-3]
            self.tabla_ventas.setItem(i, 4, QTableWidgetItem(hora))

        for k, lbl in self.cards_metodo.items():
            lbl.setText(_p(totales_metodo[k]))

        if self.periodo_actual == "hoy":
            hoy = QDate.currentDate()
            self.prod_desde.setDate(hoy); self.prod_hasta.setDate(hoy)
        elif self.periodo_actual == "semana":
            self.prod_desde.setDate(QDate.currentDate().addDays(-7)); self.prod_hasta.setDate(QDate.currentDate())
        elif self.periodo_actual == "mes":
            self.prod_desde.setDate(QDate(QDate.currentDate().year(), QDate.currentDate().month(), 1)); self.prod_hasta.setDate(QDate.currentDate())
        elif self.periodo_actual == "anio":
            self.prod_desde.setDate(QDate(QDate.currentDate().year(), 1, 1)); self.prod_hasta.setDate(QDate.currentDate())
        elif self.periodo_actual == "rango":
            self.prod_desde.setDate(self.fecha_desde.date()); self.prod_hasta.setDate(self.fecha_hasta.date())
        self.cargar_productos_por_fecha()
        self._cargar_departamentos()

    def _cargar_departamentos(self):
        import calendar as _cal
        from datetime import date as _date, timedelta as _td

        hoy = _date.today()
        if self.periodo_actual == "hoy":
            d_act, h_act = hoy.isoformat(), hoy.isoformat()
            d_prv = h_prv = (hoy - _td(days=1)).isoformat()
            label_prv = "vs ayer"
        elif self.periodo_actual == "semana":
            d_act = (hoy - _td(days=7)).isoformat(); h_act = hoy.isoformat()
            d_prv = (hoy - _td(days=14)).isoformat(); h_prv = (hoy - _td(days=8)).isoformat()
            label_prv = "vs sem. ant."
        elif self.periodo_actual == "mes":
            ini = hoy.replace(day=1)
            d_act = ini.isoformat(); h_act = hoy.isoformat()
            p_ini = _date(ini.year - 1, 12, 1) if ini.month == 1 else _date(ini.year, ini.month - 1, 1)
            p_dia = min(hoy.day, _cal.monthrange(p_ini.year, p_ini.month)[1])
            d_prv = p_ini.isoformat(); h_prv = _date(p_ini.year, p_ini.month, p_dia).isoformat()
            label_prv = "vs mes ant."
        elif self.periodo_actual == "anio":
            d_act = hoy.replace(month=1, day=1).isoformat(); h_act = hoy.isoformat()
            d_prv = _date(hoy.year - 1, 1, 1).isoformat()
            h_prv = _date(hoy.year - 1, hoy.month, min(hoy.day, _cal.monthrange(hoy.year - 1, hoy.month)[1])).isoformat()
            label_prv = "vs año ant."
        elif self.periodo_actual == "rango":
            d_act = self.fecha_desde.date().toString("yyyy-MM-dd")
            h_act = self.fecha_hasta.date().toString("yyyy-MM-dd")
            desde_d = self.fecha_desde.date().toPyDate()
            hasta_d = self.fecha_hasta.date().toPyDate()
            delta = (hasta_d - desde_d).days + 1
            d_prv = (desde_d - _td(days=delta)).isoformat()
            h_prv = (desde_d - _td(days=1)).isoformat()
            label_prv = "vs período ant."
        else:
            return
        p_act = {"desde": f"{d_act}T00:00:00", "hasta": f"{h_act}T23:59:59"}
        p_prv = {"desde": f"{d_prv}T00:00:00", "hasta": f"{h_prv}T23:59:59"}
        lbl = label_prv
        def _fetch():
            try:
                r_act = requests.get(f"{API_URL}/reportes/departamentos", params=p_act, timeout=5)
                r_prv = requests.get(f"{API_URL}/reportes/departamentos", params=p_prv, timeout=5)
                act = r_act.json() if r_act.status_code == 200 else {}
                prv = r_prv.json() if r_prv.status_code == 200 else {}
                QTimer.singleShot(0, lambda a=act, p=prv: self._aplicar_departamentos(a, p, lbl))
            except Exception as e:
                print(f"Error departamentos: {e}")
        threading.Thread(target=_fetch, daemon=True).start()

    def _aplicar_departamentos(self, act, prv, label_prv):
        carne_a = float(act.get("carniceria", 0)); carne_p = float(prv.get("carniceria", 0))
        fiamb_a = float(act.get("fiambreria", 0)); fiamb_p = float(prv.get("fiambreria", 0))
        self.lbl_carne_val.setText(_p(carne_a))
        self.lbl_fiamb_val.setText(_p(fiamb_a))
        def _cmp(a, p):
            if p == 0: return "", "#a0a0b0"
            pct = ((a - p) / p) * 100
            return (f"↑ {pct:.1f}% {label_prv}", "#27ae60") if pct >= 0 else (f"↓ {abs(pct):.1f}% {label_prv}", "#e74c3c")
        txt_c, col_c = _cmp(carne_a, carne_p)
        txt_f, col_f = _cmp(fiamb_a, fiamb_p)
        self.lbl_carne_comp.setText(txt_c)
        self.lbl_carne_comp.setStyleSheet(f"color: {col_c}; font-size: 10px; background: transparent;")
        self.lbl_fiamb_comp.setText(txt_f)
        self.lbl_fiamb_comp.setStyleSheet(f"color: {col_f}; font-size: 10px; background: transparent;")

    def cargar_productos_por_fecha(self):
        desde = self.prod_desde.date().toString("yyyy-MM-dd")
        hasta = self.prod_hasta.date().toString("yyyy-MM-dd")
        def _fetch():
            try:
                r = requests.get(f"{API_URL}/reportes/productos-por-fecha",
                    params={"desde": desde, "hasta": hasta}, timeout=8)
                if r.status_code == 200:
                    QTimer.singleShot(0, lambda d=r.json(): self._aplicar_productos(d))
                else:
                    QTimer.singleShot(0, lambda: (
                        self.tabla_top.setRowCount(0),
                        self.lbl_prod_total.setText("Sin datos")
                    ))
            except Exception as e:
                print(f"Error productos: {e}")
        threading.Thread(target=_fetch, daemon=True).start()

    def _aplicar_productos(self, productos):
        self.tabla_top.setRowCount(len(productos))
        total_monto = 0.0; total_cant = 0.0
        for i, p in enumerate(productos):
            self.tabla_top.setItem(i, 0, QTableWidgetItem(p["nombre"]))
            item_cant = QTableWidgetItem(f"{float(p['cantidad']):g}")
            item_cant.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tabla_top.setItem(i, 1, item_cant)
            item_tick = QTableWidgetItem(str(p["tickets"]))
            item_tick.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tabla_top.setItem(i, 2, item_tick)
            self.tabla_top.setItem(i, 3, QTableWidgetItem(_p(float(p['facturado']))))
            total_cant  += float(p["cantidad"])
            total_monto += float(p["facturado"])
        self.lbl_prod_total.setText(
            f"{len(productos)} productos · {total_cant:,.0f} unid. · {_p(total_monto)} total")

    def _exportar_pdf(self):
        from datetime import date as _date
        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.lib import colors as _rl_colors
            from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
            from reportlab.lib.styles import ParagraphStyle
            from reportlab.lib.units import cm
        except ImportError:
            QMessageBox.critical(self, "Error", "Librería reportlab no disponible.")
            return

        periodo_labels = {"hoy": "Hoy", "semana": "Ultimos 7 dias", "mes": "Este mes", "anio": "Este anio", "rango": "Rango"}
        label = periodo_labels.get(self.periodo_actual, self.periodo_actual)
        nombre_def = f"JuanaCash_Reporte_{self.periodo_actual}_{_date.today().strftime('%Y%m%d')}.pdf"
        escritorio = os.path.join(os.path.expanduser("~"), "Desktop")
        ruta, _ = QFileDialog.getSaveFileName(self, "Guardar PDF", os.path.join(escritorio, nombre_def), "PDF (*.pdf)")
        if not ruta:
            return
        try:
            url = f"{API_URL}/reportes/{self.periodo_actual}"
            params = {"desde": self.fecha_desde.date().toString("yyyy-MM-dd"),
                      "hasta": self.fecha_hasta.date().toString("yyyy-MM-dd")} if self.periodo_actual == "rango" else {}
            r = requests.get(url, params=params, timeout=10)
            if r.status_code != 200:
                QMessageBox.warning(self, "Error", "No se pudieron obtener los datos."); return
            d = r.json()
        except Exception as e:
            QMessageBox.warning(self, "Error", f"Sin conexion: {e}"); return

        desde_p = self.prod_desde.date().toString("yyyy-MM-dd")
        hasta_p = self.prod_hasta.date().toString("yyyy-MM-dd")
        try:
            r2 = requests.get(f"{API_URL}/reportes/productos-por-fecha",
                              params={"desde": desde_p, "hasta": hasta_p}, timeout=10)
            productos = r2.json() if r2.status_code == 200 else []
        except Exception:
            productos = []

        def _fmt(v): return f"${float(v):,.0f}".replace(",", ".")
        ventas = [v for v in d.get("ventas", []) if v.get("estado") == "completada"]
        total   = sum(float(v["total"]) for v in ventas)
        tickets = len(ventas)
        prom    = total / tickets if tickets > 0 else 0
        desglose = {}
        for v in ventas:
            m1 = v.get("metodo_pago", "efectivo")
            m2 = v.get("metodo_secundario")
            if m2:
                monto2 = float(v.get("monto_secundario", 0))
                monto1 = float(v["total"]) - monto2
                desglose[m1] = desglose.get(m1, 0.0) + monto1
                desglose[m2] = desglose.get(m2, 0.0) + monto2
            else:
                desglose[m1] = desglose.get(m1, 0.0) + float(v["total"])

        doc = SimpleDocTemplate(ruta, pagesize=A4,
                                leftMargin=1.5*cm, rightMargin=1.5*cm,
                                topMargin=2*cm, bottomMargin=2*cm)
        _ROJO  = _rl_colors.HexColor("#e94560")
        _GRIS  = _rl_colors.HexColor("#555555")
        _DARK  = _rl_colors.HexColor("#1a1a2e")
        _WHITE = _rl_colors.white
        t_titulo = ParagraphStyle("titulo", fontSize=20, fontName="Helvetica-Bold", textColor=_ROJO, spaceAfter=4)
        t_sub    = ParagraphStyle("sub",    fontSize=11, fontName="Helvetica",      textColor=_GRIS, spaceAfter=14)
        t_sec    = ParagraphStyle("sec",    fontSize=12, fontName="Helvetica-Bold", textColor=_DARK, spaceBefore=12, spaceAfter=6)

        story = [
            Paragraph("JUANA CASH — REPORTE DE VENTAS", t_titulo),
            Paragraph(f"{label}   |   Generado: {_date.today().strftime('%d/%m/%Y')}", t_sub),
        ]
        story.append(Paragraph("Resumen", t_sec))
        resumen_data = [["Total periodo", "Tickets", "Ticket promedio"],
                        [_fmt(total), str(tickets), _fmt(prom)]]
        tbl_res = Table(resumen_data, colWidths=[5.5*cm, 4*cm, 5.5*cm])
        tbl_res.setStyle(TableStyle([
            ("BACKGROUND",(0,0),(-1,0),_DARK),("TEXTCOLOR",(0,0),(-1,0),_WHITE),
            ("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),("FONTSIZE",(0,0),(-1,0),10),
            ("FONTSIZE",(0,1),(-1,1),13),("FONTNAME",(0,1),(-1,1),"Helvetica-Bold"),
            ("TEXTCOLOR",(0,1),(-1,1),_ROJO),("ALIGN",(0,0),(-1,-1),"CENTER"),
            ("VALIGN",(0,0),(-1,-1),"MIDDLE"),
            ("ROWBACKGROUNDS",(0,1),(-1,1),[_rl_colors.HexColor("#f8f8f8")]),
            ("BOX",(0,0),(-1,-1),0.5,_rl_colors.HexColor("#cccccc")),
            ("INNERGRID",(0,0),(-1,-1),0.3,_rl_colors.HexColor("#dddddd")),
            ("TOPPADDING",(0,0),(-1,-1),8),("BOTTOMPADDING",(0,0),(-1,-1),8),
        ]))
        story.append(tbl_res)
        if desglose:
            story.append(Paragraph("Metodos de pago", t_sec))
            metodos_data = [["Metodo", "Total"]] + [[k.replace("_"," ").title(), _fmt(v)] for k, v in sorted(desglose.items(), key=lambda x: -x[1])]
            tbl_met = Table(metodos_data, colWidths=[9*cm, 6*cm])
            tbl_met.setStyle(TableStyle([
                ("BACKGROUND",(0,0),(-1,0),_DARK),("TEXTCOLOR",(0,0),(-1,0),_WHITE),
                ("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),("FONTSIZE",(0,0),(-1,-1),10),
                ("ROWBACKGROUNDS",(0,1),(-1,-1),[_rl_colors.white,_rl_colors.HexColor("#f8f8f8")]),
                ("ALIGN",(1,0),(1,-1),"RIGHT"),
                ("BOX",(0,0),(-1,-1),0.5,_rl_colors.HexColor("#cccccc")),
                ("INNERGRID",(0,0),(-1,-1),0.3,_rl_colors.HexColor("#dddddd")),
                ("TOPPADDING",(0,0),(-1,-1),6),("BOTTOMPADDING",(0,0),(-1,-1),6),
            ]))
            story.append(tbl_met)
        if productos:
            story.append(Paragraph(f"Productos vendidos ({len(productos)})", t_sec))
            prod_data = [["Producto", "Cant.", "Tickets", "Total"]]
            for p in productos[:50]:
                prod_data.append([p["nombre"], f"{float(p['cantidad']):g}", str(p["tickets"]), _fmt(float(p["facturado"]))])
            tbl_prod = Table(prod_data, colWidths=[9*cm, 2.5*cm, 2.5*cm, 4*cm])
            tbl_prod.setStyle(TableStyle([
                ("BACKGROUND",(0,0),(-1,0),_DARK),("TEXTCOLOR",(0,0),(-1,0),_WHITE),
                ("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),("FONTSIZE",(0,0),(-1,-1),9),
                ("ROWBACKGROUNDS",(0,1),(-1,-1),[_rl_colors.white,_rl_colors.HexColor("#f8f8f8")]),
                ("ALIGN",(1,0),(-1,-1),"CENTER"),("ALIGN",(3,0),(3,-1),"RIGHT"),
                ("BOX",(0,0),(-1,-1),0.5,_rl_colors.HexColor("#cccccc")),
                ("INNERGRID",(0,0),(-1,-1),0.3,_rl_colors.HexColor("#dddddd")),
                ("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5),
            ]))
            story.append(tbl_prod)
        try:
            doc.build(story)
            QMessageBox.information(self, "PDF generado", f"Guardado en:\n{ruta}")
        except Exception as e:
            QMessageBox.critical(self, "Error al generar PDF", str(e))

    # ── TAB 4: TURNOS ────────────────────────────────────────────────────────
    def _build_tab_turnos(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        titulo = QLabel("📅 Ventas por Turno")
        titulo.setFont(QFont("Segoe UI", 18, QFont.Weight.Bold))
        titulo.setStyleSheet(f"color: {_TXT};")
        layout.addWidget(titulo)

        sub = QLabel("Compará el turno mañana vs tarde en un rango de fechas. Podés filtrar por producto.")
        sub.setStyleSheet(f"color: {_MUT}; font-size: 12px;")
        layout.addWidget(sub)

        # Filtros
        filtros = QHBoxLayout()
        filtros.setSpacing(10)
        _lbl = f"color: {_MUT}; font-size: 12px;"
        _dte = f"background: {_CARD}; color: {_TXT}; border: 1.5px solid {_BOR}; border-radius: 6px; font-size: 12px; padding: 2px 6px;"

        filtros.addWidget(QLabel("Desde:", styleSheet=_lbl))
        self.turn_desde = QDateEdit(QDate(QDate.currentDate().year(), QDate.currentDate().month(), 1))
        self.turn_desde.setCalendarPopup(True); self.turn_desde.setFixedHeight(34)
        self.turn_desde.setStyleSheet(_dte)
        filtros.addWidget(self.turn_desde)

        filtros.addWidget(QLabel("Hasta:", styleSheet=_lbl))
        self.turn_hasta = QDateEdit(QDate.currentDate())
        self.turn_hasta.setCalendarPopup(True); self.turn_hasta.setFixedHeight(34)
        self.turn_hasta.setStyleSheet(_dte)
        filtros.addWidget(self.turn_hasta)

        filtros.addWidget(QLabel("Producto (opcional):", styleSheet=_lbl))
        self.turn_nombre = QLineEdit()
        self.turn_nombre.setPlaceholderText("Ej: coca cola, carniceria...")
        self.turn_nombre.setFixedHeight(34)
        self.turn_nombre.setStyleSheet(f"background: {_CARD}; color: {_TXT}; border: 1.5px solid {_BOR}; border-radius: 6px; font-size: 13px; padding: 0 10px;")
        self.turn_nombre.returnPressed.connect(self._cargar_turnos)
        filtros.addWidget(self.turn_nombre, 1)

        btn_buscar = QPushButton("Buscar")
        btn_buscar.setFixedSize(90, 34)
        btn_buscar.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_buscar.setStyleSheet(f"QPushButton {{ background: {_PRI}; color: white; border-radius: 6px; font-size: 13px; font-weight: bold; }} QPushButton:hover {{ background: {_T['primary_hover']}; }}")
        btn_buscar.clicked.connect(self._cargar_turnos)
        filtros.addWidget(btn_buscar)

        btn_turn_pdf = QPushButton("📄 PDF")
        btn_turn_pdf.setFixedSize(80, 34)
        btn_turn_pdf.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_turn_pdf.setStyleSheet("QPushButton { background: #7c3aed; color: white; border-radius: 6px; font-weight: bold; font-size: 12px; } QPushButton:hover { background: #6d28d9; }")
        btn_turn_pdf.clicked.connect(self._exportar_turn_pdf)
        filtros.addWidget(btn_turn_pdf)

        btn_turn_xls = QPushButton("📊 Excel")
        btn_turn_xls.setFixedSize(85, 34)
        btn_turn_xls.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_turn_xls.setStyleSheet("QPushButton { background: #15803d; color: white; border-radius: 6px; font-weight: bold; font-size: 12px; } QPushButton:hover { background: #166534; }")
        btn_turn_xls.clicked.connect(self._exportar_turn_excel)
        filtros.addWidget(btn_turn_xls)

        btn_turn_wa = QPushButton("📱 WhatsApp")
        btn_turn_wa.setFixedSize(110, 34)
        btn_turn_wa.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_turn_wa.setStyleSheet("QPushButton { background: #25d366; color: white; border-radius: 6px; font-weight: bold; font-size: 12px; } QPushButton:hover { background: #1ebe5d; }")
        btn_turn_wa.clicked.connect(self._enviar_turn_whatsapp)
        filtros.addWidget(btn_turn_wa)

        layout.addLayout(filtros)

        # Botones rápidos de turno
        turno_lay = QHBoxLayout()
        turno_lay.setSpacing(8)
        _btn_t = f"QPushButton {{ background: {_T['primary_light']}; color: {_PRI}; border-radius: 6px; font-size: 12px; font-weight: bold; border: 1.5px solid {_PRI}; padding: 4px 16px; }} QPushButton:hover {{ background: {_PRI}; color: white; }}"
        self.turn_filtro = "todos"
        for texto, key in [("Todos", "todos"), ("☀️ Mañana", "mañana"), ("🌙 Tarde", "tarde")]:
            btn = QPushButton(texto)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(_btn_t)
            btn.clicked.connect(lambda _, k=key: self._set_turno_filtro(k))
            turno_lay.addWidget(btn)
        turno_lay.addStretch()
        layout.addLayout(turno_lay)

        # Cards resumen
        cards_lay = QHBoxLayout()
        cards_lay.setSpacing(12)
        self.turn_card_man  = self._turn_card("☀️ TOTAL MAÑANA",  "$0", "#F59E0B")
        self.turn_card_tard = self._turn_card("🌙 TOTAL TARDE",   "$0", "#6366F1")
        self.turn_card_tot  = self._turn_card("💰 TOTAL GENERAL", "$0", "#10B981")
        for card, _ in [self.turn_card_man, self.turn_card_tard, self.turn_card_tot]:
            cards_lay.addWidget(card)
        layout.addLayout(cards_lay)

        self.turn_lbl_prod = QLabel("")
        self.turn_lbl_prod.setStyleSheet(f"color: {_MUT}; font-size: 12px;")
        layout.addWidget(self.turn_lbl_prod)

        # Tabla
        self.tabla_turnos = QTableWidget()
        self.tabla_turnos.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabla_turnos.setAlternatingRowColors(True)
        self.tabla_turnos.setStyleSheet("background: #16213e; color: white; gridline-color: #0f3460;")
        layout.addWidget(self.tabla_turnos)

        return w

    def _turn_card(self, titulo, valor, color):
        f = QFrame()
        f.setStyleSheet(f"background: #16213e; border-left: 4px solid {color}; border-radius: 8px;")
        l = QVBoxLayout(f); l.setContentsMargins(16, 10, 16, 10)
        l.addWidget(QLabel(titulo, styleSheet=f"color: {color}; font-size: 10px; font-weight: bold; background: transparent;"))
        lbl = QLabel(valor)
        lbl.setStyleSheet("color: white; font-size: 20px; font-weight: bold; background: transparent;")
        l.addWidget(lbl)
        return f, lbl

    def _set_turno_filtro(self, key):
        self.turn_filtro = key
        self._cargar_turnos()

    def _cargar_turnos(self):
        desde = self.turn_desde.date().toString("yyyy-MM-dd")
        hasta = self.turn_hasta.date().toString("yyyy-MM-dd")
        nombre = self.turn_nombre.text().strip()
        turno = self.turn_filtro

        self.turn_lbl_prod.setText("Buscando...")
        self.tabla_turnos.setRowCount(0)

        try:
            params = {"desde": desde, "hasta": hasta}
            if nombre: params["nombre"] = nombre
            if turno != "todos": params["turno"] = turno
            r = requests.get(f"{API_URL}/reportes/por-turno", params=params, timeout=30)
            data = r.json() if r.status_code == 200 else None
        except Exception:
            data = None
        self._aplicar_turnos(data)

    # ── TAB 3: BUSCAR PRODUCTO ───────────────────────────────────────────────
    def _build_tab_buscar(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        titulo = QLabel("🔍 Buscar ventas por producto")
        titulo.setFont(QFont("Segoe UI", 18, QFont.Weight.Bold))
        titulo.setStyleSheet(f"color: {_TXT};")
        layout.addWidget(titulo)

        sub = QLabel("Escribí el nombre de un producto y ves en qué tickets se vendió, con fecha y hora.")
        sub.setStyleSheet(f"color: {_MUT}; font-size: 12px;")
        layout.addWidget(sub)

        busq_lay = QHBoxLayout()
        self.buscar_prod_input = QLineEdit()
        self.buscar_prod_input.setPlaceholderText("Ej: dulce de leche, coca cola, azúcar...")
        self.buscar_prod_input.setFixedHeight(40)
        self.buscar_prod_input.setStyleSheet(f"""
            QLineEdit {{ background: {_CARD}; color: {_TXT}; border: 1.5px solid {_BOR};
                border-radius: 8px; font-size: 14px; padding: 0 12px; }}
            QLineEdit:focus {{ border-color: {_PRI}; }}
        """)
        self.buscar_prod_input.returnPressed.connect(self._buscar_ventas_producto)
        busq_lay.addWidget(self.buscar_prod_input)

        self.buscar_prod_dias = QLineEdit("30")
        self.buscar_prod_dias.setFixedSize(60, 40)
        self.buscar_prod_dias.setStyleSheet(f"background: {_CARD}; color: {_TXT}; border: 1.5px solid {_BOR}; border-radius: 8px; font-size: 13px; padding: 0 8px;")
        self.buscar_prod_dias.setToolTip("Días hacia atrás a buscar")
        busq_lay.addWidget(QLabel("días:", styleSheet=f"color: {_MUT}; font-size: 12px;"))
        busq_lay.addWidget(self.buscar_prod_dias)

        btn_buscar = QPushButton("Buscar")
        btn_buscar.setFixedSize(100, 40)
        btn_buscar.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_buscar.setStyleSheet(f"QPushButton {{ background: {_PRI}; color: white; border-radius: 8px; font-size: 14px; font-weight: bold; }} QPushButton:hover {{ background: {_T['primary_hover']}; }}")
        btn_buscar.clicked.connect(self._buscar_ventas_producto)
        busq_lay.addWidget(btn_buscar)

        btn_busq_pdf = QPushButton("📄 PDF")
        btn_busq_pdf.setFixedSize(80, 40)
        btn_busq_pdf.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_busq_pdf.setStyleSheet("QPushButton { background: #7c3aed; color: white; border-radius: 8px; font-weight: bold; font-size: 13px; } QPushButton:hover { background: #6d28d9; }")
        btn_busq_pdf.clicked.connect(self._exportar_buscar_pdf)
        busq_lay.addWidget(btn_busq_pdf)

        btn_busq_xls = QPushButton("📊 Excel")
        btn_busq_xls.setFixedSize(90, 40)
        btn_busq_xls.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_busq_xls.setStyleSheet("QPushButton { background: #15803d; color: white; border-radius: 8px; font-weight: bold; font-size: 13px; } QPushButton:hover { background: #166534; }")
        btn_busq_xls.clicked.connect(self._exportar_buscar_excel)
        busq_lay.addWidget(btn_busq_xls)

        btn_busq_wa = QPushButton("📱 WhatsApp")
        btn_busq_wa.setFixedSize(115, 40)
        btn_busq_wa.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_busq_wa.setStyleSheet("QPushButton { background: #25d366; color: white; border-radius: 8px; font-weight: bold; font-size: 13px; } QPushButton:hover { background: #1ebe5d; }")
        btn_busq_wa.clicked.connect(self._enviar_buscar_whatsapp)
        busq_lay.addWidget(btn_busq_wa)

        layout.addLayout(busq_lay)

        self.buscar_prod_lbl = QLabel("")
        self.buscar_prod_lbl.setStyleSheet(f"color: {_MUT}; font-size: 12px;")
        layout.addWidget(self.buscar_prod_lbl)

        self.tabla_buscar = QTableWidget()
        self.tabla_buscar.setColumnCount(7)
        self.tabla_buscar.setHorizontalHeaderLabels(["Producto", "Fecha", "Hora", "Ticket", "Cajera", "Cant.", "Total $"])
        self.tabla_buscar.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for i in range(1, 7):
            self.tabla_buscar.horizontalHeader().setSectionResizeMode(i, QHeaderView.ResizeMode.ResizeToContents)
        self.tabla_buscar.setStyleSheet("background: #16213e; color: white; gridline-color: #0f3460;")
        self.tabla_buscar.setAlternatingRowColors(True)
        self.tabla_buscar.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.tabla_buscar)

        return w

    def _buscar_ventas_producto(self):
        nombre = self.buscar_prod_input.text().strip()
        if not nombre:
            return
        try:
            dias = int(self.buscar_prod_dias.text().strip() or "30")
        except ValueError:
            dias = 30

        self.buscar_prod_lbl.setText("Buscando...")
        self.tabla_buscar.setRowCount(0)
        try:
            r = requests.get(f"{API_URL}/ventas/buscar-por-nombre",
                             params={"nombre": nombre, "dias": dias}, timeout=30)
            data = r.json() if r.status_code == 200 else None
        except Exception:
            data = None
        self._aplicar_buscar(data, nombre, dias)

    def _aplicar_turnos(self, data):
        if data is None:
            self.turn_lbl_prod.setText("Error al conectar con el servidor.")
            return
        filas    = data.get("filas", [])
        resumen  = data.get("resumen", {})
        nombre_b = data.get("nombre_buscado", "")
        tiene_producto = bool(nombre_b)
        if tiene_producto:
            self.turn_card_man[1].setText(_p(resumen.get("prod_manana", 0)))
            self.turn_card_tard[1].setText(_p(resumen.get("prod_tarde", 0)))
            self.turn_card_tot[1].setText(_p(resumen.get("prod_manana", 0) + resumen.get("prod_tarde", 0)))
            self.turn_lbl_prod.setText(f"Mostrando ventas de '{nombre_b}' — {len(filas)} días con ventas")
        else:
            self.turn_card_man[1].setText(_p(resumen.get("manana", 0)))
            self.turn_card_tard[1].setText(_p(resumen.get("tarde", 0)))
            self.turn_card_tot[1].setText(_p(resumen.get("total", 0)))
            self.turn_lbl_prod.setText(f"{len(filas)} registros encontrados")
        cols = (["Fecha", "Turno", "Cajera", "Tickets", nombre_b.title(), "Total turno"]
                if tiene_producto else
                ["Fecha", "Turno", "Cajera", "Tickets", "Carnicería", "Fiambrería", "Total"])
        self.tabla_turnos.setColumnCount(len(cols))
        self.tabla_turnos.setHorizontalHeaderLabels(cols)
        self.tabla_turnos.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.tabla_turnos.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        for i in range(1, len(cols)):
            if i != 2:
                self.tabla_turnos.horizontalHeader().setSectionResizeMode(i, QHeaderView.ResizeMode.ResizeToContents)
        self.tabla_turnos.setRowCount(len(filas))
        for row, f in enumerate(filas):
            turno_txt = "☀️ Mañana" if f["turno"] == "mañana" else "🌙 Tarde"
            color = QColor("#2d2a1a") if f["turno"] == "mañana" else QColor("#1a1a2d")
            vals = ([f["fecha"], turno_txt, f["cajera"], str(f["tickets"]),
                     _p(f.get("producto_total") or 0), _p(f["total"])]
                    if tiene_producto else
                    [f["fecha"], turno_txt, f["cajera"], str(f["tickets"]),
                     _p(f["carniceria"]), _p(f["fiambreria"]), _p(f["total"])])
            for col, val in enumerate(vals):
                cell = QTableWidgetItem(val)
                cell.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                cell.setBackground(QBrush(color))
                self.tabla_turnos.setItem(row, col, cell)

    def _aplicar_buscar(self, data, nombre, dias):
        if data is None:
            self.buscar_prod_lbl.setText("Error al conectar con el servidor.")
            return
        resultados = data.get("resultados", [])
        total_tickets = data.get("total_tickets", 0)
        self.buscar_prod_lbl.setText(
            f"Se encontraron {total_tickets} ventas de '{nombre}' en los últimos {dias} días."
        )
        self.tabla_buscar.setRowCount(len(resultados))
        for row, item in enumerate(resultados):
            vals = [
                item.get("producto", ""),
                item.get("fecha", ""),
                item.get("hora", ""),
                str(item.get("ticket", "")),
                item.get("cajero", ""),
                f"{float(item.get('cantidad', 0)):g}",
                _p(item.get("subtotal", 0)),
            ]
            for col, val in enumerate(vals):
                cell = QTableWidgetItem(val)
                cell.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.tabla_buscar.setItem(row, col, cell)

    # ── EXPORTAR DEPARTAMENTOS ───────────────────────────────────────────────
    def _exportar_dep_excel(self):
        from datetime import date as _date
        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill, Alignment
        except ImportError:
            QMessageBox.critical(self, "Error", "Librería openpyxl no disponible.")
            return
        if self.dep_tabla.rowCount() == 0:
            QMessageBox.warning(self, "Sin datos", "No hay datos para exportar. Realizá una búsqueda primero.")
            return
        nombre_def = f"JuanaCash_Departamentos_{_date.today().strftime('%Y%m%d')}.xlsx"
        escritorio = os.path.join(os.path.expanduser("~"), "Desktop")
        ruta, _ = QFileDialog.getSaveFileName(self, "Guardar Excel", os.path.join(escritorio, nombre_def), "Excel (*.xlsx)")
        if not ruta:
            return
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Departamentos"
        hdr_fill = PatternFill("solid", fgColor="1a1a2e")
        hdr_font = Font(bold=True, color="FFFFFF")
        headers = ["Fecha", "Carnicería", "Fiambrería", "Total día"]
        for c, h in enumerate(headers, 1):
            cell = ws.cell(1, c, h)
            cell.font = hdr_font
            cell.fill = hdr_fill
            cell.alignment = Alignment(horizontal="center")
        for row in range(self.dep_tabla.rowCount()):
            for col in range(self.dep_tabla.columnCount()):
                item = self.dep_tabla.item(row, col)
                val = item.text() if item else ""
                ws.cell(row + 2, col + 1, val)
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = 18
        ws.append([])
        ws.append(["TOTALES", self.dep_lbl_carne_tot.text(), self.dep_lbl_fiamb_tot.text(), self.dep_lbl_total.text()])
        try:
            wb.save(ruta)
            QMessageBox.information(self, "Excel generado", f"Guardado en:\n{ruta}")
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def _exportar_dep_pdf(self):
        from datetime import date as _date
        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.lib import colors as _c
            from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
            from reportlab.lib.styles import ParagraphStyle
            from reportlab.lib.units import cm
        except ImportError:
            QMessageBox.critical(self, "Error", "Librería reportlab no disponible.")
            return
        if self.dep_tabla.rowCount() == 0:
            QMessageBox.warning(self, "Sin datos", "No hay datos para exportar. Realizá una búsqueda primero.")
            return
        nombre_def = f"JuanaCash_Departamentos_{_date.today().strftime('%Y%m%d')}.pdf"
        escritorio = os.path.join(os.path.expanduser("~"), "Desktop")
        ruta, _ = QFileDialog.getSaveFileName(self, "Guardar PDF", os.path.join(escritorio, nombre_def), "PDF (*.pdf)")
        if not ruta:
            return
        doc = SimpleDocTemplate(ruta, pagesize=A4, leftMargin=1.5*cm, rightMargin=1.5*cm, topMargin=2*cm, bottomMargin=2*cm)
        _DARK = _c.HexColor("#1a1a2e"); _WHITE = _c.white; _ROJO = _c.HexColor("#e74c3c")
        t_tit = ParagraphStyle("t", fontSize=18, fontName="Helvetica-Bold", textColor=_ROJO, spaceAfter=4)
        t_sub = ParagraphStyle("s", fontSize=10, fontName="Helvetica", textColor=_c.HexColor("#555555"), spaceAfter=14)
        desde = self.dep_desde.date().toString("dd/MM/yyyy")
        hasta = self.dep_hasta.date().toString("dd/MM/yyyy")
        story = [
            Paragraph("JUANA CASH — DEPARTAMENTOS", t_tit),
            Paragraph(f"{desde} al {hasta}  |  Generado: {_date.today().strftime('%d/%m/%Y')}", t_sub),
        ]
        tabla_data = [["Fecha", "Carnicería", "Fiambrería", "Total día"]]
        for row in range(self.dep_tabla.rowCount()):
            fila = [self.dep_tabla.item(row, c).text() if self.dep_tabla.item(row, c) else "" for c in range(4)]
            tabla_data.append(fila)
        tabla_data.append(["TOTALES", self.dep_lbl_carne_tot.text(), self.dep_lbl_fiamb_tot.text(), self.dep_lbl_total.text()])
        tbl = Table(tabla_data, colWidths=[4*cm, 4.5*cm, 4.5*cm, 4*cm])
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,0), _DARK), ("TEXTCOLOR", (0,0), (-1,0), _WHITE),
            ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"), ("FONTSIZE", (0,0), (-1,-1), 9),
            ("ROWBACKGROUNDS", (0,1), (-1,-2), [_c.white, _c.HexColor("#f8f8f8")]),
            ("BACKGROUND", (0,-1), (-1,-1), _c.HexColor("#e8f5e9")),
            ("FONTNAME", (0,-1), (-1,-1), "Helvetica-Bold"),
            ("ALIGN", (1,0), (-1,-1), "RIGHT"), ("ALIGN", (0,0), (0,-1), "LEFT"),
            ("BOX", (0,0), (-1,-1), 0.5, _c.HexColor("#cccccc")),
            ("INNERGRID", (0,0), (-1,-1), 0.3, _c.HexColor("#dddddd")),
            ("TOPPADDING", (0,0), (-1,-1), 6), ("BOTTOMPADDING", (0,0), (-1,-1), 6),
        ]))
        story.append(tbl)
        try:
            doc.build(story)
            QMessageBox.information(self, "PDF generado", f"Guardado en:\n{ruta}")
        except Exception as e:
            QMessageBox.critical(self, "Error al generar PDF", str(e))

    # ── EXPORTAR TURNOS ──────────────────────────────────────────────────────
    def _exportar_turn_excel(self):
        from datetime import date as _date
        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill, Alignment
        except ImportError:
            QMessageBox.critical(self, "Error", "Librería openpyxl no disponible.")
            return
        if self.tabla_turnos.rowCount() == 0:
            QMessageBox.warning(self, "Sin datos", "No hay datos para exportar. Realizá una búsqueda primero.")
            return
        nombre_def = f"JuanaCash_Turnos_{_date.today().strftime('%Y%m%d')}.xlsx"
        escritorio = os.path.join(os.path.expanduser("~"), "Desktop")
        ruta, _ = QFileDialog.getSaveFileName(self, "Guardar Excel", os.path.join(escritorio, nombre_def), "Excel (*.xlsx)")
        if not ruta:
            return
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Turnos"
        hdr_fill = PatternFill("solid", fgColor="1a1a2e")
        hdr_font = Font(bold=True, color="FFFFFF")
        col_count = self.tabla_turnos.columnCount()
        for c in range(col_count):
            hdr_item = self.tabla_turnos.horizontalHeaderItem(c)
            cell = ws.cell(1, c + 1, hdr_item.text() if hdr_item else "")
            cell.font = hdr_font
            cell.fill = hdr_fill
            cell.alignment = Alignment(horizontal="center")
        for row in range(self.tabla_turnos.rowCount()):
            for col in range(col_count):
                item = self.tabla_turnos.item(row, col)
                val = item.text() if item else ""
                ws.cell(row + 2, col + 1, val)
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = 16
        ws.append([])
        ws.append(["TOTALES", "", "", "", self.turn_card_man[1].text(), self.turn_card_tard[1].text(), self.turn_card_tot[1].text()])
        try:
            wb.save(ruta)
            QMessageBox.information(self, "Excel generado", f"Guardado en:\n{ruta}")
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def _exportar_turn_pdf(self):
        from datetime import date as _date
        try:
            from reportlab.lib.pagesizes import A4, landscape
            from reportlab.lib import colors as _c
            from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
            from reportlab.lib.styles import ParagraphStyle
            from reportlab.lib.units import cm
        except ImportError:
            QMessageBox.critical(self, "Error", "Librería reportlab no disponible.")
            return
        if self.tabla_turnos.rowCount() == 0:
            QMessageBox.warning(self, "Sin datos", "No hay datos para exportar. Realizá una búsqueda primero.")
            return
        nombre_def = f"JuanaCash_Turnos_{_date.today().strftime('%Y%m%d')}.pdf"
        escritorio = os.path.join(os.path.expanduser("~"), "Desktop")
        ruta, _ = QFileDialog.getSaveFileName(self, "Guardar PDF", os.path.join(escritorio, nombre_def), "PDF (*.pdf)")
        if not ruta:
            return
        doc = SimpleDocTemplate(ruta, pagesize=landscape(A4), leftMargin=1.5*cm, rightMargin=1.5*cm, topMargin=2*cm, bottomMargin=2*cm)
        _DARK = _c.HexColor("#1a1a2e"); _WHITE = _c.white; _AMARILLO = _c.HexColor("#e94560")
        t_tit = ParagraphStyle("t", fontSize=16, fontName="Helvetica-Bold", textColor=_AMARILLO, spaceAfter=4)
        t_sub = ParagraphStyle("s", fontSize=9, fontName="Helvetica", textColor=_c.HexColor("#555555"), spaceAfter=12)
        desde = self.turn_desde.date().toString("dd/MM/yyyy")
        hasta = self.turn_hasta.date().toString("dd/MM/yyyy")
        story = [
            Paragraph("JUANA CASH — VENTAS POR TURNO", t_tit),
            Paragraph(f"{desde} al {hasta}  |  Generado: {_date.today().strftime('%d/%m/%Y')}", t_sub),
        ]
        col_count = self.tabla_turnos.columnCount()
        headers = [self.tabla_turnos.horizontalHeaderItem(c).text() if self.tabla_turnos.horizontalHeaderItem(c) else "" for c in range(col_count)]
        tabla_data = [headers]
        for row in range(self.tabla_turnos.rowCount()):
            fila = [self.tabla_turnos.item(row, c).text() if self.tabla_turnos.item(row, c) else "" for c in range(col_count)]
            tabla_data.append(fila)
        tbl = Table(tabla_data, colWidths=[22*cm / col_count] * col_count)
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,0), _DARK), ("TEXTCOLOR", (0,0), (-1,0), _WHITE),
            ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"), ("FONTSIZE", (0,0), (-1,-1), 8),
            ("ROWBACKGROUNDS", (0,1), (-1,-1), [_c.white, _c.HexColor("#f8f8f8")]),
            ("ALIGN", (0,0), (-1,-1), "CENTER"),
            ("BOX", (0,0), (-1,-1), 0.5, _c.HexColor("#cccccc")),
            ("INNERGRID", (0,0), (-1,-1), 0.3, _c.HexColor("#dddddd")),
            ("TOPPADDING", (0,0), (-1,-1), 5), ("BOTTOMPADDING", (0,0), (-1,-1), 5),
        ]))
        story.append(tbl)
        try:
            doc.build(story)
            QMessageBox.information(self, "PDF generado", f"Guardado en:\n{ruta}")
        except Exception as e:
            QMessageBox.critical(self, "Error al generar PDF", str(e))

    # ── EXPORTAR BUSCAR PRODUCTO ─────────────────────────────────────────────
    def _exportar_buscar_excel(self):
        from datetime import date as _date
        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill, Alignment
        except ImportError:
            QMessageBox.critical(self, "Error", "Librería openpyxl no disponible.")
            return
        if self.tabla_buscar.rowCount() == 0:
            QMessageBox.warning(self, "Sin datos", "No hay datos para exportar. Realizá una búsqueda primero.")
            return
        nombre = self.buscar_prod_input.text().strip().replace(" ", "_") or "producto"
        nombre_def = f"JuanaCash_Buscar_{nombre}_{_date.today().strftime('%Y%m%d')}.xlsx"
        escritorio = os.path.join(os.path.expanduser("~"), "Desktop")
        ruta, _ = QFileDialog.getSaveFileName(self, "Guardar Excel", os.path.join(escritorio, nombre_def), "Excel (*.xlsx)")
        if not ruta:
            return
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Buscar Producto"
        hdr_fill = PatternFill("solid", fgColor="1a1a2e")
        hdr_font = Font(bold=True, color="FFFFFF")
        headers = ["Producto", "Fecha", "Hora", "Ticket", "Cajera", "Cant.", "Total $"]
        for c, h in enumerate(headers, 1):
            cell = ws.cell(1, c, h)
            cell.font = hdr_font
            cell.fill = hdr_fill
            cell.alignment = Alignment(horizontal="center")
        for row in range(self.tabla_buscar.rowCount()):
            for col in range(self.tabla_buscar.columnCount()):
                item = self.tabla_buscar.item(row, col)
                ws.cell(row + 2, col + 1, item.text() if item else "")
        widths = [30, 12, 10, 10, 18, 8, 14]
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w
        ws.append([])
        ws.append(["", "", "", "", "", "", self.buscar_prod_lbl.text()])
        try:
            wb.save(ruta)
            QMessageBox.information(self, "Excel generado", f"Guardado en:\n{ruta}")
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def _exportar_buscar_pdf(self):
        from datetime import date as _date
        try:
            from reportlab.lib.pagesizes import A4, landscape
            from reportlab.lib import colors as _c
            from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
            from reportlab.lib.styles import ParagraphStyle
            from reportlab.lib.units import cm
        except ImportError:
            QMessageBox.critical(self, "Error", "Librería reportlab no disponible.")
            return
        if self.tabla_buscar.rowCount() == 0:
            QMessageBox.warning(self, "Sin datos", "No hay datos para exportar. Realizá una búsqueda primero.")
            return
        nombre = self.buscar_prod_input.text().strip().replace(" ", "_") or "producto"
        nombre_def = f"JuanaCash_Buscar_{nombre}_{_date.today().strftime('%Y%m%d')}.pdf"
        escritorio = os.path.join(os.path.expanduser("~"), "Desktop")
        ruta, _ = QFileDialog.getSaveFileName(self, "Guardar PDF", os.path.join(escritorio, nombre_def), "PDF (*.pdf)")
        if not ruta:
            return
        doc = SimpleDocTemplate(ruta, pagesize=landscape(A4), leftMargin=1.5*cm, rightMargin=1.5*cm, topMargin=2*cm, bottomMargin=2*cm)
        _DARK = _c.HexColor("#1a1a2e"); _WHITE = _c.white; _ROJO = _c.HexColor("#e94560")
        t_tit = ParagraphStyle("t", fontSize=16, fontName="Helvetica-Bold", textColor=_ROJO, spaceAfter=4)
        t_sub = ParagraphStyle("s", fontSize=9, fontName="Helvetica", textColor=_c.HexColor("#555555"), spaceAfter=12)
        prod_txt = self.buscar_prod_input.text().strip() or "producto"
        story = [
            Paragraph(f"JUANA CASH — BÚSQUEDA: {prod_txt.upper()}", t_tit),
            Paragraph(f"{self.buscar_prod_lbl.text()}  |  Generado: {_date.today().strftime('%d/%m/%Y')}", t_sub),
        ]
        headers = ["Producto", "Fecha", "Hora", "Ticket", "Cajera", "Cant.", "Total $"]
        tabla_data = [headers]
        for row in range(self.tabla_buscar.rowCount()):
            fila = [self.tabla_buscar.item(row, c).text() if self.tabla_buscar.item(row, c) else "" for c in range(7)]
            tabla_data.append(fila)
        col_ws = [7*cm, 3*cm, 2.5*cm, 2.5*cm, 5*cm, 2*cm, 3*cm]
        tbl = Table(tabla_data, colWidths=col_ws)
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,0), _DARK), ("TEXTCOLOR", (0,0), (-1,0), _WHITE),
            ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"), ("FONTSIZE", (0,0), (-1,-1), 8),
            ("ROWBACKGROUNDS", (0,1), (-1,-1), [_c.white, _c.HexColor("#f8f8f8")]),
            ("ALIGN", (1,0), (-1,-1), "CENTER"), ("ALIGN", (0,0), (0,-1), "LEFT"),
            ("BOX", (0,0), (-1,-1), 0.5, _c.HexColor("#cccccc")),
            ("INNERGRID", (0,0), (-1,-1), 0.3, _c.HexColor("#dddddd")),
            ("TOPPADDING", (0,0), (-1,-1), 5), ("BOTTOMPADDING", (0,0), (-1,-1), 5),
        ]))
        story.append(tbl)
        try:
            doc.build(story)
            QMessageBox.information(self, "PDF generado", f"Guardado en:\n{ruta}")
        except Exception as e:
            QMessageBox.critical(self, "Error al generar PDF", str(e))

    # ── WHATSAPP ─────────────────────────────────────────────────────────────
    def _wa_enviar_archivo(self, generar_pdf_func, nombre_sugerido, caption):
        import base64, tempfile
        from PyQt6.QtWidgets import QInputDialog
        telefono, ok = QInputDialog.getText(
            self, "Enviar por WhatsApp",
            "Número de teléfono (ej: 1155550000):",
        )
        if not ok or not telefono.strip():
            return
        telefono = telefono.strip()
        tmp = os.path.join(tempfile.gettempdir(), nombre_sugerido)
        try:
            generar_pdf_func(tmp)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"No se pudo generar el archivo:\n{e}")
            return
        try:
            with open(tmp, "rb") as f:
                data_b64 = base64.b64encode(f.read()).decode("utf-8")
            r = requests.post(
                "http://127.0.0.1:3001/send-file",
                json={
                    "phone": telefono,
                    "filename": nombre_sugerido,
                    "mimetype": "application/pdf",
                    "data": data_b64,
                    "caption": caption
                },
                timeout=30
            )
            resp = r.json()
            if resp.get("ok"):
                QMessageBox.information(self, "Enviado", f"Archivo enviado a {telefono} ✓")
            else:
                QMessageBox.warning(self, "Error WhatsApp", resp.get("error", "Error desconocido"))
        except Exception as e:
            QMessageBox.critical(self, "Error", f"No se pudo conectar al servidor WhatsApp:\n{e}")
        finally:
            try:
                os.remove(tmp)
            except Exception:
                pass

    def _enviar_dep_whatsapp(self):
        from datetime import date as _date
        if self.dep_tabla.rowCount() == 0:
            QMessageBox.warning(self, "Sin datos", "No hay datos. Realizá una búsqueda primero.")
            return
        desde = self.dep_desde.date().toString("dd/MM/yyyy")
        hasta = self.dep_hasta.date().toString("dd/MM/yyyy")
        caption = f"Departamentos {desde} al {hasta}\nCarnicería: {self.dep_lbl_carne_tot.text()} | Fiambrería: {self.dep_lbl_fiamb_tot.text()} | Total: {self.dep_lbl_total.text()}"
        nombre = f"Dep_{_date.today().strftime('%Y%m%d')}.pdf"
        def _gen(ruta):
            self._exportar_dep_pdf_a(ruta)
        self._wa_enviar_archivo(_gen, nombre, caption)

    def _exportar_dep_pdf_a(self, ruta):
        from datetime import date as _date
        from reportlab.lib.pagesizes import A4
        from reportlab.lib import colors as _c
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.lib.units import cm
        doc = SimpleDocTemplate(ruta, pagesize=A4, leftMargin=1.5*cm, rightMargin=1.5*cm, topMargin=2*cm, bottomMargin=2*cm)
        _DARK = _c.HexColor("#1a1a2e"); _WHITE = _c.white; _ROJO = _c.HexColor("#e74c3c")
        t_tit = ParagraphStyle("t", fontSize=18, fontName="Helvetica-Bold", textColor=_ROJO, spaceAfter=4)
        t_sub = ParagraphStyle("s", fontSize=10, fontName="Helvetica", textColor=_c.HexColor("#555555"), spaceAfter=14)
        desde = self.dep_desde.date().toString("dd/MM/yyyy")
        hasta = self.dep_hasta.date().toString("dd/MM/yyyy")
        story = [
            Paragraph("JUANA CASH — DEPARTAMENTOS", t_tit),
            Paragraph(f"{desde} al {hasta}  |  Generado: {_date.today().strftime('%d/%m/%Y')}", t_sub),
        ]
        tabla_data = [["Fecha", "Carnicería", "Fiambrería", "Total día"]]
        for row in range(self.dep_tabla.rowCount()):
            fila = [self.dep_tabla.item(row, c).text() if self.dep_tabla.item(row, c) else "" for c in range(4)]
            tabla_data.append(fila)
        tabla_data.append(["TOTALES", self.dep_lbl_carne_tot.text(), self.dep_lbl_fiamb_tot.text(), self.dep_lbl_total.text()])
        tbl = Table(tabla_data, colWidths=[4*cm, 4.5*cm, 4.5*cm, 4*cm])
        tbl.setStyle(TableStyle([
            ("BACKGROUND",(0,0),(-1,0),_DARK),("TEXTCOLOR",(0,0),(-1,0),_WHITE),
            ("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),("FONTSIZE",(0,0),(-1,-1),9),
            ("ROWBACKGROUNDS",(0,1),(-1,-2),[_c.white,_c.HexColor("#f8f8f8")]),
            ("BACKGROUND",(0,-1),(-1,-1),_c.HexColor("#e8f5e9")),
            ("FONTNAME",(0,-1),(-1,-1),"Helvetica-Bold"),
            ("ALIGN",(1,0),(-1,-1),"RIGHT"),("ALIGN",(0,0),(0,-1),"LEFT"),
            ("BOX",(0,0),(-1,-1),0.5,_c.HexColor("#cccccc")),
            ("INNERGRID",(0,0),(-1,-1),0.3,_c.HexColor("#dddddd")),
            ("TOPPADDING",(0,0),(-1,-1),6),("BOTTOMPADDING",(0,0),(-1,-1),6),
        ]))
        story.append(tbl)
        doc.build(story)

    def _enviar_turn_whatsapp(self):
        from datetime import date as _date
        if self.tabla_turnos.rowCount() == 0:
            QMessageBox.warning(self, "Sin datos", "No hay datos. Realizá una búsqueda primero.")
            return
        desde = self.turn_desde.date().toString("dd/MM/yyyy")
        hasta = self.turn_hasta.date().toString("dd/MM/yyyy")
        caption = f"Turnos {desde} al {hasta}\nMañana: {self.turn_card_man[1].text()} | Tarde: {self.turn_card_tard[1].text()} | Total: {self.turn_card_tot[1].text()}"
        nombre = f"Turnos_{_date.today().strftime('%Y%m%d')}.pdf"
        def _gen(ruta):
            self._exportar_turn_pdf_a(ruta)
        self._wa_enviar_archivo(_gen, nombre, caption)

    def _exportar_turn_pdf_a(self, ruta):
        from datetime import date as _date
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.lib import colors as _c
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.lib.units import cm
        doc = SimpleDocTemplate(ruta, pagesize=landscape(A4), leftMargin=1.5*cm, rightMargin=1.5*cm, topMargin=2*cm, bottomMargin=2*cm)
        _DARK = _c.HexColor("#1a1a2e"); _WHITE = _c.white; _ROJO = _c.HexColor("#e94560")
        t_tit = ParagraphStyle("t", fontSize=16, fontName="Helvetica-Bold", textColor=_ROJO, spaceAfter=4)
        t_sub = ParagraphStyle("s", fontSize=9, fontName="Helvetica", textColor=_c.HexColor("#555555"), spaceAfter=12)
        desde = self.turn_desde.date().toString("dd/MM/yyyy")
        hasta = self.turn_hasta.date().toString("dd/MM/yyyy")
        story = [
            Paragraph("JUANA CASH — VENTAS POR TURNO", t_tit),
            Paragraph(f"{desde} al {hasta}  |  Generado: {_date.today().strftime('%d/%m/%Y')}", t_sub),
        ]
        col_count = self.tabla_turnos.columnCount()
        headers = [self.tabla_turnos.horizontalHeaderItem(c).text() if self.tabla_turnos.horizontalHeaderItem(c) else "" for c in range(col_count)]
        tabla_data = [headers]
        for row in range(self.tabla_turnos.rowCount()):
            fila = [self.tabla_turnos.item(row, c).text() if self.tabla_turnos.item(row, c) else "" for c in range(col_count)]
            tabla_data.append(fila)
        tbl = Table(tabla_data, colWidths=[22*cm / col_count] * col_count)
        tbl.setStyle(TableStyle([
            ("BACKGROUND",(0,0),(-1,0),_DARK),("TEXTCOLOR",(0,0),(-1,0),_WHITE),
            ("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),("FONTSIZE",(0,0),(-1,-1),8),
            ("ROWBACKGROUNDS",(0,1),(-1,-1),[_c.white,_c.HexColor("#f8f8f8")]),
            ("ALIGN",(0,0),(-1,-1),"CENTER"),
            ("BOX",(0,0),(-1,-1),0.5,_c.HexColor("#cccccc")),
            ("INNERGRID",(0,0),(-1,-1),0.3,_c.HexColor("#dddddd")),
            ("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5),
        ]))
        story.append(tbl)
        doc.build(story)

    def _enviar_buscar_whatsapp(self):
        from datetime import date as _date
        if self.tabla_buscar.rowCount() == 0:
            QMessageBox.warning(self, "Sin datos", "No hay datos. Realizá una búsqueda primero.")
            return
        prod_txt = self.buscar_prod_input.text().strip() or "producto"
        caption = f"Búsqueda: {prod_txt}\n{self.buscar_prod_lbl.text()}"
        nombre = f"Buscar_{prod_txt.replace(' ','_')}_{_date.today().strftime('%Y%m%d')}.pdf"
        def _gen(ruta):
            self._exportar_buscar_pdf_a(ruta)
        self._wa_enviar_archivo(_gen, nombre, caption)

    def _exportar_buscar_pdf_a(self, ruta):
        from datetime import date as _date
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.lib import colors as _c
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.lib.units import cm
        doc = SimpleDocTemplate(ruta, pagesize=landscape(A4), leftMargin=1.5*cm, rightMargin=1.5*cm, topMargin=2*cm, bottomMargin=2*cm)
        _DARK = _c.HexColor("#1a1a2e"); _WHITE = _c.white; _ROJO = _c.HexColor("#e94560")
        t_tit = ParagraphStyle("t", fontSize=16, fontName="Helvetica-Bold", textColor=_ROJO, spaceAfter=4)
        t_sub = ParagraphStyle("s", fontSize=9, fontName="Helvetica", textColor=_c.HexColor("#555555"), spaceAfter=12)
        prod_txt = self.buscar_prod_input.text().strip() or "producto"
        story = [
            Paragraph(f"JUANA CASH — BÚSQUEDA: {prod_txt.upper()}", t_tit),
            Paragraph(f"{self.buscar_prod_lbl.text()}  |  Generado: {_date.today().strftime('%d/%m/%Y')}", t_sub),
        ]
        headers = ["Producto", "Fecha", "Hora", "Ticket", "Cajera", "Cant.", "Total $"]
        tabla_data = [headers]
        for row in range(self.tabla_buscar.rowCount()):
            fila = [self.tabla_buscar.item(row, c).text() if self.tabla_buscar.item(row, c) else "" for c in range(7)]
            tabla_data.append(fila)
        col_ws = [7*cm, 3*cm, 2.5*cm, 2.5*cm, 5*cm, 2*cm, 3*cm]
        tbl = Table(tabla_data, colWidths=col_ws)
        tbl.setStyle(TableStyle([
            ("BACKGROUND",(0,0),(-1,0),_DARK),("TEXTCOLOR",(0,0),(-1,0),_WHITE),
            ("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),("FONTSIZE",(0,0),(-1,-1),8),
            ("ROWBACKGROUNDS",(0,1),(-1,-1),[_c.white,_c.HexColor("#f8f8f8")]),
            ("ALIGN",(1,0),(-1,-1),"CENTER"),("ALIGN",(0,0),(0,-1),"LEFT"),
            ("BOX",(0,0),(-1,-1),0.5,_c.HexColor("#cccccc")),
            ("INNERGRID",(0,0),(-1,-1),0.3,_c.HexColor("#dddddd")),
            ("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5),
        ]))
        story.append(tbl)
        doc.build(story)

    def showEvent(self, event):
        super().showEvent(event)
        self.cargar_datos()
