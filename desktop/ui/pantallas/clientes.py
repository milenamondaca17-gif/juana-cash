import requests
import calendar
from datetime import date as _date_type
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                              QPushButton, QLineEdit, QFrame, QMessageBox,
                              QTableWidget, QTableWidgetItem, QHeaderView,
                              QDialog, QFormLayout, QDoubleSpinBox, QMenu, QComboBox,
                              QTabWidget, QDateEdit, QGridLayout, QScrollArea,
                              QSizePolicy, QSplitter, QTextEdit, QProgressBar,
                              QApplication, QFileDialog, QListWidget, QListWidgetItem)
from PyQt6.QtCore import QDate, Qt, QSize
from PyQt6.QtGui import QFont, QColor

API_URL = "http://127.0.0.1:8000"

from ui.theme import get_tema as _gt
_T = _gt()
_BG = _T["bg_app"]; _CARD = _T["bg_card"]; _TXT = _T["text_main"]
_MUT = _T["text_muted"]; _PRI = _T["primary"]; _DGR = _T["danger"]
_BOR = _T["border"]; _OK = _T["success"]

def _p(v):
    return f"${float(v):,.0f}".replace(",", ".")

class ClienteDialog(QDialog):
    def __init__(self, parent=None, cliente=None):
        super().__init__(parent)
        self.cliente = cliente
        self.setWindowTitle("✏️ Editar cliente" if cliente else "➕ Nuevo cliente")
        self.setMinimumWidth(420)
        self.setStyleSheet(f"background-color: {_CARD}; color: {_TXT};")
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(24, 24, 24, 24)

        titulo = QLabel("👤 Datos del cliente")
        titulo.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))
        titulo.setStyleSheet(f"color: {_PRI}; background: transparent;")
        layout.addWidget(titulo)

        estilo_input = f"QLineEdit {{ background: {_BG}; border: 1.5px solid {_BOR}; border-radius: 8px; padding: 8px; color: {_TXT}; font-size: 14px; }}"
        estilo_spin  = f"QDoubleSpinBox {{ background: {_BG}; border: 1.5px solid {_BOR}; border-radius: 8px; padding: 8px; color: {_TXT}; font-size: 14px; }}"

        form = QFormLayout()
        form.setSpacing(10)

        self.input_nombre = QLineEdit()
        self.input_nombre.setStyleSheet(estilo_input)
        self.input_nombre.setFixedHeight(40)
        form.addRow("Nombre *:", self.input_nombre)

        self.input_telefono = QLineEdit()
        self.input_telefono.setStyleSheet(estilo_input)
        self.input_telefono.setFixedHeight(40)
        form.addRow("Teléfono:", self.input_telefono)

        self.input_email = QLineEdit()
        self.input_email.setStyleSheet(estilo_input)
        self.input_email.setFixedHeight(40)
        form.addRow("Email:", self.input_email)

        self.input_direccion = QLineEdit()
        self.input_direccion.setStyleSheet(estilo_input)
        self.input_direccion.setFixedHeight(40)
        form.addRow("Dirección:", self.input_direccion)

        self.input_nacimiento = QLineEdit()
        self.input_nacimiento.setPlaceholderText("DD/MM/AAAA")
        self.input_nacimiento.setStyleSheet(estilo_input)
        self.input_nacimiento.setFixedHeight(40)
        form.addRow("Nacimiento:", self.input_nacimiento)

        self.input_limite = QDoubleSpinBox()
        self.input_limite.setRange(0, 9999999)
        self.input_limite.setPrefix("$")
        self.input_limite.setDecimals(2)
        self.input_limite.setFixedHeight(40)
        self.input_limite.setStyleSheet(estilo_spin)
        form.addRow("Límite crédito:", self.input_limite)

        self.input_notas = QLineEdit()
        self.input_notas.setStyleSheet(estilo_input)
        self.input_notas.setFixedHeight(40)
        form.addRow("Notas:", self.input_notas)

        layout.addLayout(form)

        if self.cliente:
            self.input_nombre.setText(self.cliente.get("nombre", ""))
            self.input_telefono.setText(self.cliente.get("telefono") or "")
            self.input_email.setText(self.cliente.get("email") or "")
            self.input_direccion.setText(self.cliente.get("direccion") or "")
            self.input_nacimiento.setText(self.cliente.get("fecha_nacimiento") or "")
            self.input_limite.setValue(float(self.cliente.get("limite_credito", 0)))
            self.input_notas.setText(self.cliente.get("notas") or "")

        btns = QHBoxLayout()
        btn_cancelar = QPushButton("Cancelar")
        btn_cancelar.setFixedHeight(44)
        btn_cancelar.setStyleSheet(f"QPushButton {{ background: transparent; color: {_MUT}; border: 1.5px solid {_BOR}; border-radius: 8px; font-weight: bold; }}")
        btn_cancelar.clicked.connect(self.reject)
        btns.addWidget(btn_cancelar)

        btn_guardar = QPushButton("💾 Guardar")
        btn_guardar.setFixedHeight(44)
        btn_guardar.setStyleSheet(f"QPushButton {{ background: {_PRI}; color: white; border-radius: 8px; font-size: 14px; font-weight: bold; }} QPushButton:hover {{ background: {_T['primary_hover']}; }}")
        btn_guardar.clicked.connect(self.guardar)
        btns.addWidget(btn_guardar)
        layout.addLayout(btns)

    def guardar(self):
        if not self.input_nombre.text().strip():
            QMessageBox.warning(self, "Error", "El nombre es obligatorio")
            return
        self.accept()

    def get_datos(self):
        return {
            "nombre":           self.input_nombre.text().strip(),
            "telefono":         self.input_telefono.text().strip() or None,
            "email":            self.input_email.text().strip() or None,
            "direccion":        self.input_direccion.text().strip() or None,
            "fecha_nacimiento": self.input_nacimiento.text().strip() or None,
            "limite_credito":   self.input_limite.value(),
            "notas":            self.input_notas.text().strip() or None,
        }


class HistorialDialog(QDialog):
    def __init__(self, parent=None, cliente_id=None, nombre=""):
        super().__init__(parent)
        self.cliente_id = cliente_id
        self.nombre     = nombre
        self._movimientos = []
        self._anio  = _date_type.today().year
        self._mes   = _date_type.today().month
        self.setWindowTitle(f"Historial — {nombre}")
        self.setMinimumSize(780, 600)
        self.setStyleSheet(f"background: {_BG}; color: {_TXT};")
        self._setup_ui()
        self._cargar()

    # ── UI ────────────────────────────────────────────────────────────────────
    def _setup_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        # Encabezado
        hdr = QHBoxLayout()
        lbl_titulo = QLabel(f"📋  {self.nombre}")
        lbl_titulo.setFont(QFont("Arial", 15, QFont.Weight.Bold))
        lbl_titulo.setStyleSheet(f"color: {_PRI};")
        hdr.addWidget(lbl_titulo)
        hdr.addStretch()
        self.lbl_deuda = QLabel("Deuda: —")
        self.lbl_deuda.setStyleSheet("color: #e94560; font-size: 14px; font-weight: bold;")
        hdr.addWidget(self.lbl_deuda)
        root.addLayout(hdr)

        # Totales
        tot = QHBoxLayout()
        self.lbl_compras = QLabel("Total comprado: —")
        self.lbl_compras.setStyleSheet(f"color: #e74c3c; font-size: 12px;")
        self.lbl_pagos_tot = QLabel("Total pagado: —")
        self.lbl_pagos_tot.setStyleSheet(f"color: #2ecc71; font-size: 12px;")
        tot.addWidget(self.lbl_compras)
        tot.addSpacing(24)
        tot.addWidget(self.lbl_pagos_tot)
        tot.addStretch()
        root.addLayout(tot)

        sep = QFrame(); sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color: {_BOR};"); root.addWidget(sep)

        # ── Navegación de mes ─────────────────────────────────────────────────
        nav = QHBoxLayout()
        btn_prev = QPushButton("←")
        btn_prev.setFixedSize(32, 32)
        btn_prev.setStyleSheet(f"QPushButton{{background:{_CARD};color:{_TXT};border:1px solid {_BOR};border-radius:6px;font-size:16px;}} QPushButton:hover{{background:{_T['bg_hover']};}}")
        btn_prev.clicked.connect(self._mes_anterior)
        self.lbl_mes = QLabel()
        self.lbl_mes.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_mes.setFont(QFont("Arial", 12, QFont.Weight.Bold))
        self.lbl_mes.setStyleSheet(f"color: {_TXT};")
        btn_next = QPushButton("→")
        btn_next.setFixedSize(32, 32)
        btn_next.setStyleSheet(btn_prev.styleSheet())
        btn_next.clicked.connect(self._mes_siguiente)
        nav.addWidget(btn_prev)
        nav.addStretch()
        nav.addWidget(self.lbl_mes)
        nav.addStretch()
        nav.addWidget(btn_next)
        root.addLayout(nav)

        # ── Almanaque ─────────────────────────────────────────────────────────
        self._grid_frame = QFrame()
        self._grid_frame.setStyleSheet(f"background:{_CARD}; border-radius:10px;")
        self._grid_layout = QGridLayout(self._grid_frame)
        self._grid_layout.setSpacing(4)
        self._grid_layout.setContentsMargins(10, 10, 10, 10)
        root.addWidget(self._grid_frame)

        sep2 = QFrame(); sep2.setFrameShape(QFrame.Shape.HLine)
        sep2.setStyleSheet(f"color: {_BOR};"); root.addWidget(sep2)

        # ── Panel de detalle ──────────────────────────────────────────────────
        lbl_det = QLabel("Detalle del día:")
        lbl_det.setStyleSheet(f"color:{_MUT}; font-size:12px;")
        root.addWidget(lbl_det)

        self._detalle = QLabel("Tocá un día marcado para ver el detalle.")
        self._detalle.setWordWrap(True)
        self._detalle.setMinimumHeight(80)
        self._detalle.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self._detalle.setStyleSheet(f"background:{_CARD}; border-radius:8px; padding:12px; color:{_TXT}; font-size:13px;")
        root.addWidget(self._detalle)

        btn_cerrar = QPushButton("Cerrar")
        btn_cerrar.setFixedHeight(38)
        btn_cerrar.setStyleSheet(f"QPushButton{{background:{_CARD};color:{_TXT};border:1px solid {_BOR};border-radius:8px;font-size:13px;}} QPushButton:hover{{background:{_T['bg_hover']};}}")
        btn_cerrar.clicked.connect(self.accept)
        root.addWidget(btn_cerrar)

    # ── Datos ─────────────────────────────────────────────────────────────────
    def _cargar(self):
        try:
            r = requests.get(f"{API_URL}/clientes/{self.cliente_id}/historial", timeout=5)
            if r.status_code != 200:
                return
            data = r.json()
            c = data.get("cliente", {})
            self.lbl_deuda.setText(f"Deuda: {_p(c.get('deuda_actual', 0))}")
            self.lbl_compras.setText(f"Total comprado: {_p(data.get('total_compras', 0))}")
            self.lbl_pagos_tot.setText(f"Total pagado: {_p(data.get('total_pagos', 0))}")
            self._movimientos = data.get("movimientos", [])
            self._dibujar_mes()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"No se pudo cargar el historial\n{e}")

    # ── Almanaque ─────────────────────────────────────────────────────────────
    def _dibujar_mes(self):
        # Limpiar grilla
        while self._grid_layout.count():
            item = self._grid_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        meses_es = ["Enero","Febrero","Marzo","Abril","Mayo","Junio",
                    "Julio","Agosto","Septiembre","Octubre","Noviembre","Diciembre"]
        self.lbl_mes.setText(f"{meses_es[self._mes - 1]}  {self._anio}")

        dias_sem = ["Lu", "Ma", "Mi", "Ju", "Vi", "Sa", "Do"]
        for col, d in enumerate(dias_sem):
            lbl = QLabel(d)
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setStyleSheet(f"color:{_MUT}; font-size:11px; font-weight:bold;")
            self._grid_layout.addWidget(lbl, 0, col)

        # Agrupar movimientos del mes por día
        eventos_dia = {}   # dia_int -> {"compra": [...], "pago": [...]}
        for m in self._movimientos:
            f = m.get("fecha", "")[:10]
            try:
                y, mo, d = int(f[:4]), int(f[5:7]), int(f[8:10])
            except Exception:
                continue
            if y == self._anio and mo == self._mes:
                eventos_dia.setdefault(d, {"compra": [], "pago": []})
                eventos_dia[d][m["tipo"]].append(m)

        # Primer día de la semana del mes (lunes=0)
        primer_dia, total_dias = calendar.monthrange(self._anio, self._mes)

        fila = 1
        col  = primer_dia
        for dia in range(1, total_dias + 1):
            ev = eventos_dia.get(dia, {})
            tiene_compra = bool(ev.get("compra"))
            tiene_pago   = bool(ev.get("pago"))

            btn = QPushButton(str(dia))
            btn.setFixedSize(46, 38)
            btn.setFont(QFont("Arial", 11))

            if tiene_compra and tiene_pago:
                bg, fg = "#b8860b", "white"
            elif tiene_compra:
                bg, fg = "#c0392b", "white"
            elif tiene_pago:
                bg, fg = "#27ae60", "white"
            else:
                bg, fg = _CARD, _MUT

            btn.setStyleSheet(
                f"QPushButton{{background:{bg};color:{fg};border-radius:6px;"
                f"border:1px solid {_BOR};}}"
                f"QPushButton:hover{{opacity:0.85;}}"
            )

            if tiene_compra or tiene_pago:
                btn.clicked.connect(lambda _, d=dia, e=ev: self._mostrar_detalle(d, e))
            else:
                btn.setEnabled(False)

            self._grid_layout.addWidget(btn, fila, col)
            col += 1
            if col > 6:
                col = 0
                fila += 1

    def _mostrar_detalle(self, dia, eventos):
        lineas = [f"<b>{dia:02d}/{self._mes:02d}/{self._anio}</b><br>"]
        for m in eventos.get("compra", []):
            lineas.append(f"🔴 <b>Compra:</b> {m['descripcion']} — <b>{_p(m['monto'])}</b>")
        for m in eventos.get("pago", []):
            lineas.append(f"🟢 <b>Pago:</b> {m['descripcion']} — <b>{_p(m['monto'])}</b>")
        self._detalle.setText("<br>".join(lineas))

    def _mes_anterior(self):
        if self._mes == 1:
            self._mes = 12; self._anio -= 1
        else:
            self._mes -= 1
        self._detalle.setText("Tocá un día marcado para ver el detalle.")
        self._dibujar_mes()

    def _mes_siguiente(self):
        if self._mes == 12:
            self._mes = 1; self._anio += 1
        else:
            self._mes += 1
        self._detalle.setText("Tocá un día marcado para ver el detalle.")
        self._dibujar_mes()


class ClientesScreen(QWidget):
    def __init__(self):
        super().__init__()
        self.clientes = []
        self._clientes_visibles = []
        self.usuario_actual = {}
        self.setup_ui()

    def set_usuario(self, usuario):
        self.usuario_actual = usuario or {}

    def _puede_cargar_fiado(self):
        rol    = self.usuario_actual.get("rol", "")
        nombre = self.usuario_actual.get("nombre", "").lower()
        return rol in ("admin", "encargado") or "fernanda" in nombre

    def setup_ui(self):
        self.setStyleSheet(f"background-color: {_BG}; color: {_TXT};")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.tabs = QTabWidget()
        self.tabs.setStyleSheet(f"""
            QTabWidget::pane {{ border: none; background: {_BG}; }}
            QTabBar::tab {{ background: {_BG}; color: {_MUT}; padding: 12px 24px;
                            border: none; font-size: 13px; font-weight: bold;
                            border-bottom: 2px solid transparent; }}
            QTabBar::tab:selected {{ color: {_PRI}; border-bottom: 2px solid {_PRI}; }}
            QTabBar::tab:hover {{ color: {_TXT}; }}
        """)

        tab1 = QWidget()
        tab1.setStyleSheet(f"background: {_BG};")
        self._build_tab_clientes(tab1)
        self.tabs.addTab(tab1, "👥 Clientes")

        tab2 = QWidget()
        tab2.setStyleSheet(f"background: {_BG};")
        self._build_tab_fiados(tab2)
        self.tabs.addTab(tab2, "📅 Fiados por día")

        self.tabs.currentChanged.connect(self._on_tab_changed)
        outer.addWidget(self.tabs)

    def _build_tab_clientes(self, widget):
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        header = QHBoxLayout()
        titulo = QLabel("👥 Clientes")
        titulo.setFont(QFont("Segoe UI", 20, QFont.Weight.Bold))
        titulo.setStyleSheet(f"color: {_TXT}; background: transparent;")
        header.addWidget(titulo)
        header.addStretch()

        self.input_buscar = QLineEdit()
        self.input_buscar.setPlaceholderText("🔍 Buscar cliente...")
        self.input_buscar.setFixedWidth(220)
        self.input_buscar.setFixedHeight(36)
        self.input_buscar.textChanged.connect(self.filtrar)
        header.addWidget(self.input_buscar)

        btn_nuevo = QPushButton("➕ Nuevo cliente")
        btn_nuevo.setFixedHeight(36)
        btn_nuevo.setStyleSheet(f"QPushButton {{ background: {_PRI}; color: white; border-radius: 8px; padding: 0 16px; font-weight: bold; }} QPushButton:hover {{ background: {_T['primary_hover']}; }}")
        btn_nuevo.clicked.connect(self.nuevo_cliente)
        header.addWidget(btn_nuevo)

        self.btn_wa = QPushButton("📱 Contactos WA")
        self.btn_wa.setFixedHeight(36)
        self.btn_wa.setCheckable(True)
        self.btn_wa.setStyleSheet("""
            QPushButton { background: #25D366; color: white; border-radius: 8px; padding: 0 14px; font-weight: bold; font-size: 12px; }
            QPushButton:checked { background: #128C7E; }
            QPushButton:hover { background: #1ebe57; }
        """)
        self.btn_wa.toggled.connect(self._toggle_filtro_wa)
        header.addWidget(self.btn_wa)

        self.btn_difusion = QPushButton("📢 Difusión")
        self.btn_difusion.setFixedHeight(36)
        self.btn_difusion.setVisible(False)
        self.btn_difusion.setStyleSheet("""
            QPushButton { background: #075E54; color: white; border-radius: 8px; padding: 0 14px; font-weight: bold; font-size: 12px; }
            QPushButton:hover { background: #128C7E; }
        """)
        self.btn_difusion.clicked.connect(self._difusion_wa)
        header.addWidget(self.btn_difusion)

        btn_act = QPushButton("↻")
        btn_act.setFixedSize(36, 36)
        btn_act.setStyleSheet(f"QPushButton {{ background: {_T['primary_light']}; color: {_PRI}; border-radius: 8px; border: 1.5px solid {_PRI}; }} QPushButton:hover {{ background: {_PRI}; color: white; }}")
        btn_act.clicked.connect(self.cargar_clientes)
        header.addWidget(btn_act)
        layout.addLayout(header)

        resumen = QHBoxLayout()
        self.card_total    = self.crear_card("👥 Total clientes", "0", "#2563eb")
        self.card_deudores = self.crear_card("💸 Con deuda",      "0", "#dc2626")
        self.card_puntos   = self.crear_card("⭐ Con puntos",     "0", "#d97706")
        for c in [self.card_total, self.card_deudores, self.card_puntos]:
            resumen.addWidget(c[0])
        layout.addLayout(resumen)

        self.tabla = QTableWidget()
        self.tabla.setColumnCount(9)
        self.tabla.setHorizontalHeaderLabels([
            "Nombre", "Teléfono", "Puntos ⭐", "Deuda 💸",
            "Límite", "Nacimiento", "Acciones", "Historial", ""
        ])
        self.tabla.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tabla.setColumnWidth(1, 110)
        self.tabla.setColumnWidth(2, 90)
        self.tabla.setColumnWidth(3, 90)
        self.tabla.setColumnWidth(4, 90)
        self.tabla.setColumnWidth(5, 100)
        self.tabla.setColumnWidth(6, 110)
        self.tabla.setColumnWidth(7, 90)
        self.tabla.setColumnWidth(8, 80)
        self.tabla.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabla.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        layout.addWidget(self.tabla)

    def _build_tab_fiados(self, widget):
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        header = QHBoxLayout()
        titulo = QLabel("📅 Fiados por día")
        titulo.setFont(QFont("Segoe UI", 20, QFont.Weight.Bold))
        titulo.setStyleSheet(f"color: {_TXT}; background: transparent;")
        header.addWidget(titulo)
        header.addStretch()

        estilo_fecha = f"""
            QDateEdit {{ background: {_CARD}; border: 1.5px solid {_BOR}; border-radius: 8px;
                         padding: 0 10px; color: {_TXT}; font-size: 13px; min-width: 120px; height: 36px; }}
            QDateEdit::drop-down {{ border: none; width: 20px; }}
            QDateEdit::up-button, QDateEdit::down-button {{ width: 0; }}
        """
        lbl_desde = QLabel("Desde:")
        lbl_desde.setStyleSheet(f"color: {_MUT}; font-size: 13px; background: transparent;")
        header.addWidget(lbl_desde)
        self.date_desde = QDateEdit()
        self.date_desde.setCalendarPopup(True)
        self.date_desde.setDate(QDate.currentDate().addMonths(-1))
        self.date_desde.setDisplayFormat("dd/MM/yyyy")
        self.date_desde.setStyleSheet(estilo_fecha)
        self.date_desde.dateChanged.connect(self.cargar_fiados_por_dia)
        header.addWidget(self.date_desde)

        lbl_hasta = QLabel("Hasta:")
        lbl_hasta.setStyleSheet(f"color: {_MUT}; font-size: 13px; background: transparent;")
        header.addWidget(lbl_hasta)
        self.date_hasta = QDateEdit()
        self.date_hasta.setCalendarPopup(True)
        self.date_hasta.setDate(QDate.currentDate())
        self.date_hasta.setDisplayFormat("dd/MM/yyyy")
        self.date_hasta.setStyleSheet(estilo_fecha)
        self.date_hasta.dateChanged.connect(self.cargar_fiados_por_dia)
        header.addWidget(self.date_hasta)

        btn_ref = QPushButton("↻")
        btn_ref.setFixedSize(36, 36)
        btn_ref.setStyleSheet(f"QPushButton {{ background: {_T['primary_light']}; color: {_PRI}; border-radius: 8px; border: 1.5px solid {_PRI}; }} QPushButton:hover {{ background: {_PRI}; color: white; }}")
        btn_ref.clicked.connect(self.cargar_fiados_por_dia)
        header.addWidget(btn_ref)
        layout.addLayout(header)

        resumen = QHBoxLayout()
        self.card_fiado_total     = self.crear_card("💸 Total fiado",  "$0", "#dc2626")
        self.card_fiado_pendiente = self.crear_card("⏳ Pendiente",    "$0", "#d97706")
        self.card_fiado_pagado    = self.crear_card("✅ Cobrado",      "$0", "#16a34a")
        for c in [self.card_fiado_total, self.card_fiado_pendiente, self.card_fiado_pagado]:
            resumen.addWidget(c[0])
        layout.addLayout(resumen)

        self.tabla_fiados = QTableWidget()
        self.tabla_fiados.setColumnCount(6)
        self.tabla_fiados.setHorizontalHeaderLabels(["Fecha", "Cliente", "Monto", "Descripción", "Estado", "📱"])
        self.tabla_fiados.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.tabla_fiados.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.tabla_fiados.setColumnWidth(0, 100)
        self.tabla_fiados.setColumnWidth(2, 110)
        self.tabla_fiados.setColumnWidth(4, 90)
        self.tabla_fiados.setColumnWidth(5, 40)
        self.tabla_fiados.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabla_fiados.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabla_fiados.setStyleSheet(f"""
            QTableWidget {{ background: {_CARD}; border: 1.5px solid {_BOR}; border-radius: 8px; gridline-color: {_BOR}; }}
            QHeaderView::section {{ background: {_BG}; color: {_MUT}; padding: 8px; border: none; font-weight: bold; }}
            QTableWidget::item {{ color: {_TXT}; padding: 6px; }}
            QTableWidget::item:selected {{ background: {_T['bg_hover']}; }}
        """)
        layout.addWidget(self.tabla_fiados)

    def _on_tab_changed(self, idx):
        if idx == 1:
            self.cargar_fiados_por_dia()

    def cargar_fiados_por_dia(self):
        try:
            r = requests.get(f"{API_URL}/fiados/todos", timeout=5)
            if r.status_code != 200:
                return
            fiados = r.json()

            desde = self.date_desde.date().toString("yyyy-MM-dd")
            hasta = self.date_hasta.date().toString("yyyy-MM-dd")
            fiados = [f for f in fiados
                      if desde <= (f.get("fecha") or "") <= hasta]

            total     = sum(f["monto"] for f in fiados)
            pendiente = sum(f["monto"] for f in fiados if f["estado"] in ("pendiente", "parcial"))
            pagado    = sum(f["monto"] for f in fiados if f["estado"] == "pagado")
            self.card_fiado_total[1].setText(_p(total))
            self.card_fiado_pendiente[1].setText(_p(pendiente))
            self.card_fiado_pagado[1].setText(_p(pagado))

            self._fiados_data = fiados
            self.tabla_fiados.setRowCount(len(fiados))
            for i, f in enumerate(fiados):
                self.tabla_fiados.setItem(i, 0, QTableWidgetItem(f.get("fecha") or ""))
                self.tabla_fiados.setItem(i, 1, QTableWidgetItem(f.get("cliente") or ""))

                item_monto = QTableWidgetItem(_p(f["monto"]))
                item_monto.setForeground(Qt.GlobalColor.red)
                self.tabla_fiados.setItem(i, 2, item_monto)

                self.tabla_fiados.setItem(i, 3, QTableWidgetItem(f.get("descripcion") or ""))

                estado = f.get("estado", "pendiente")
                item_est = QTableWidgetItem(estado.capitalize())
                if estado == "pagado":
                    item_est.setForeground(Qt.GlobalColor.green)
                elif estado == "parcial":
                    item_est.setForeground(Qt.GlobalColor.yellow)
                else:
                    item_est.setForeground(Qt.GlobalColor.red)
                self.tabla_fiados.setItem(i, 4, item_est)

                btn_wa = QPushButton("📲")
                btn_wa.setFixedSize(32, 28)
                btn_wa.setToolTip("Enviar ticket por WhatsApp")
                btn_wa.setStyleSheet("QPushButton { background: #25D366; color: white; border-radius: 4px; font-size: 13px; } QPushButton:hover { background: #128C7E; }")
                btn_wa.clicked.connect(lambda _, idx=i: self._enviar_whatsapp_fiado(idx))
                self.tabla_fiados.setCellWidget(i, 5, btn_wa)
        except Exception:
            pass

    def _enviar_whatsapp_fiado(self, idx):
        from ui.pantallas.whatsapp_ticket import servidor_activo, enviar_ticket_whatsapp, formatear_ticket_whatsapp
        if not hasattr(self, "_fiados_data") or idx >= len(self._fiados_data):
            return
        f = self._fiados_data[idx]
        tel = f.get("telefono", "")
        if not tel:
            QMessageBox.warning(self, "Sin teléfono",
                f"{f.get('cliente', 'El cliente')} no tiene teléfono registrado.")
            return
        if not servidor_activo():
            QMessageBox.warning(self, "WhatsApp inactivo",
                "El servidor de WhatsApp no está corriendo.")
            return

        venta_id = f.get("venta_id")
        if venta_id:
            try:
                r = requests.get(f"{API_URL}/ventas/{venta_id}/detalle", timeout=5)
                if r.status_code == 200:
                    det = r.json()
                    mensaje = formatear_ticket_whatsapp(
                        {"numero": det.get("numero", ""), "total": det.get("total", 0)},
                        det.get("items", []),
                        metodo_pago="fiado",
                        descuento=det.get("descuento", 0),
                        recargo=det.get("recargo", 0),
                        cliente=f.get("cliente", ""),
                    )
                else:
                    venta_id = None
            except Exception:
                venta_id = None

        if not venta_id:
            saldo = float(f.get("saldo", f.get("monto", 0)))
            mensaje = (
                f"*AUTOSERVICIO SAN VALENTIN*\n"
                f"📋 Recordatorio de fiado\n\n"
                f"Estimado/a {f.get('cliente', '')}:\n"
                f"El {f.get('fecha', '')} registramos un fiado de {_p(f['monto'])}\n"
            )
            if f.get("descripcion"):
                mensaje += f"Detalle: {f['descripcion']}\n"
            if saldo > 0 and saldo != float(f["monto"]):
                mensaje += f"Saldo pendiente: *{_p(saldo)}*\n"
            else:
                mensaje += f"Monto: *{_p(f['monto'])}*\n"
            mensaje += "\n_Gracias por su confianza — Juana Cash_"

        ok, respuesta = enviar_ticket_whatsapp(tel, mensaje)
        if ok:
            QMessageBox.information(self, "✅ Enviado",
                f"Ticket enviado a {f.get('cliente')} ({tel})")
        else:
            QMessageBox.warning(self, "Error al enviar", respuesta)

    def crear_card(self, titulo, valor, color):
        card = QFrame()
        card.setStyleSheet(f"QFrame {{ background: {_CARD}; border-radius: 12px; border: 1.5px solid {_BOR}; border-left: 5px solid {color}; }}")
        card.setMinimumHeight(80)
        c_layout = QVBoxLayout(card)
        c_layout.setContentsMargins(16, 10, 16, 10)
        lbl_t = QLabel(titulo)
        lbl_t.setStyleSheet(f"color: {_MUT}; font-size: 12px; font-weight: bold; background: transparent;")
        c_layout.addWidget(lbl_t)
        lbl_v = QLabel(valor)
        lbl_v.setFont(QFont("Segoe UI", 20, QFont.Weight.Bold))
        lbl_v.setStyleSheet(f"color: {color}; background: transparent;")
        c_layout.addWidget(lbl_v)
        return card, lbl_v

    def showEvent(self, event):
        super().showEvent(event)
        self.cargar_clientes()

    def cargar_clientes(self):
        try:
            r = requests.get(f"{API_URL}/clientes/", timeout=5)
            if r.status_code == 200:
                self.clientes = sorted(r.json(), key=lambda c: c.get("nombre", "").lower())
                if self.btn_wa.isChecked():
                    self._mostrar_solo_wa()
                else:
                    self.mostrar_clientes(self.clientes)
                self.actualizar_resumen()
        except Exception:
            QMessageBox.critical(self, "Error", "No se puede conectar al servidor")

    def _toggle_filtro_wa(self, activo):
        self.btn_difusion.setVisible(activo)
        if activo:
            self._mostrar_solo_wa()
        else:
            self.filtrar(self.input_buscar.text())

    def _mostrar_solo_wa(self):
        try:
            r = requests.get(f"{API_URL}/clientes/contactos-wa", timeout=5)
            if r.status_code == 200:
                self.mostrar_clientes(r.json())
        except Exception:
            pass

    def actualizar_resumen(self):
        total      = len(self.clientes)
        deudores   = sum(1 for c in self.clientes if float(c.get("deuda_actual", 0)) > 0)
        con_puntos = sum(1 for c in self.clientes if float(c.get("puntos", 0)) > 0)
        self.card_total[1].setText(str(total))
        self.card_deudores[1].setText(str(deudores))
        self.card_puntos[1].setText(str(con_puntos))

    def filtrar(self, texto):
        if self.btn_wa.isChecked():
            return
        if not texto:
            self.mostrar_clientes(self.clientes)
            return
        filtrados = [c for c in self.clientes
                     if texto.lower() in c["nombre"].lower()
                     or texto in (c.get("telefono") or "")]
        self.mostrar_clientes(filtrados)

    def mostrar_clientes(self, clientes):
        self._clientes_visibles = clientes
        self.tabla.setRowCount(len(clientes))
        for i, c in enumerate(clientes):
            self.tabla.setItem(i, 0, QTableWidgetItem(c["nombre"]))
            self.tabla.setItem(i, 1, QTableWidgetItem(c.get("telefono") or "-"))

            puntos = float(c.get("puntos", 0))
            item_pts = QTableWidgetItem(f"⭐ {puntos:.0f}")
            if puntos >= 100:
                item_pts.setForeground(Qt.GlobalColor.yellow)
            self.tabla.setItem(i, 2, item_pts)

            deuda = float(c.get("deuda_actual", 0))
            item_deuda = QTableWidgetItem(_p(deuda))
            if deuda > 0:
                item_deuda.setForeground(Qt.GlobalColor.red)
            self.tabla.setItem(i, 3, item_deuda)

            limite = float(c.get("limite_credito", 0))
            self.tabla.setItem(i, 4, QTableWidgetItem(_p(limite) if limite > 0 else "Sin límite"))
            self.tabla.setItem(i, 5, QTableWidgetItem(c.get("fecha_nacimiento") or "-"))

            # ── Botones de acciones ──────────────────────────────────────────
            btn_acc = QPushButton("⚙️ Acciones ▾")
            btn_acc.setFixedHeight(28)
            btn_acc.setStyleSheet(f"""
                QPushButton {{
                    background: {_PRI}; color: white; border-radius: 6px;
                    font-size: 11px; font-weight: bold; padding: 0 8px;
                }}
                QPushButton:hover {{ background: {_T['primary_hover']}; }}
            """)

            def _hacer_menu(idx=i, pts=puntos, deu=deuda, tel=c.get("telefono", "")):
                menu = QMenu()
                menu.setStyleSheet(f"""
                    QMenu {{ background: {_CARD}; border: 1px solid {_BOR};
                             color: {_TXT}; border-radius: 6px; padding: 4px; }}
                    QMenu::item {{ padding: 8px 20px; border-radius: 4px; }}
                    QMenu::item:selected {{ background: {_T['bg_hover']}; }}
                """)
                menu.addAction("✏️  Editar cliente",    lambda: self.editar_cliente(idx))
                if self._puede_cargar_fiado():
                    menu.addAction("💸  Cargar deuda",   lambda: self.registrar_fiado(idx))
                if deu > 0:
                    menu.addAction("💰  Registrar pago", lambda: self.registrar_pago_cliente(idx))
                if pts >= 100:
                    menu.addAction("⭐  Canjear puntos", lambda: self.canjear_puntos(idx))
                menu.addAction("🎟️  Generar cupón",     lambda: self.generar_cupon(idx))
                if tel:
                    menu.addAction("📲  Enviar WhatsApp", lambda: self._enviar_wa_individual(idx))
                menu.addSeparator()
                menu.addAction("🗑️  Eliminar cliente",  lambda: self.eliminar_cliente(
                    self.get_clientes_visibles()[idx]["id"]))
                menu.exec(btn_acc.mapToGlobal(btn_acc.rect().bottomLeft()))

            btn_acc.clicked.connect(lambda _=None, f=_hacer_menu: f())
            self.tabla.setCellWidget(i, 6, btn_acc)

            # ── Historial ───────────────────────────────────────────────────
            btn_hist = QPushButton("Ver")
            btn_hist.setFixedSize(30, 28)
            btn_hist.setToolTip("Ver historial de fiados")
            btn_hist.setStyleSheet("QPushButton { background: #3498db; color: white; border-radius: 4px; }")
            btn_hist.clicked.connect(lambda _, idx=i: self.ver_historial(idx))
            self.tabla.setCellWidget(i, 7, btn_hist)

            if self._puede_cargar_fiado():
                btn_deuda = QPushButton("💸 Deuda")
                btn_deuda.setFixedHeight(28)
                btn_deuda.setStyleSheet("QPushButton { background: #e94560; color: white; border-radius: 6px; font-size: 11px; font-weight: bold; padding: 0 6px; } QPushButton:hover { background: #c0392b; }")
                btn_deuda.clicked.connect(lambda _, idx=i: self.registrar_fiado(idx))
                self.tabla.setCellWidget(i, 8, btn_deuda)

        self.tabla.setColumnHidden(8, not self._puede_cargar_fiado())

    # ─── Acciones ─────────────────────────────────────────────────────────────

    def ver_historial(self, idx):
        c = self.get_clientes_visibles()[idx]
        dialog = HistorialDialog(self, c["id"], c["nombre"])
        dialog.exec()

    def canjear_puntos(self, idx):
        c = self.get_clientes_visibles()[idx]
        puntos = float(c.get("puntos", 0))
        bloques = int(puntos // 100)
        descuento = bloques * 1000

        resp = QMessageBox.question(
            self, "⭐ Canjear puntos",
            f"Cliente: {c['nombre']}\n"
            f"Puntos disponibles: {puntos:.0f}\n\n"
            f"Se van a canjear {bloques * 100:.0f} puntos\n"
            f"Descuento a aplicar: ${descuento:,.2f}\n\n"
            f"¿Confirmar canje?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if resp == QMessageBox.StandardButton.Yes:
            try:
                r = requests.post(f"{API_URL}/clientes/{c['id']}/canjear-puntos", timeout=5)
                if r.status_code == 200:
                    data = r.json()
                    QMessageBox.information(
                        self, "✅ Canje exitoso",
                        f"Descuento generado: ${data['descuento']:,.2f}\n"
                        f"Puntos usados: {data['puntos_usados']:.0f}\n"
                        f"Puntos restantes: {data['puntos_restantes']:.0f}"
                    )
                    self.cargar_clientes()
                else:
                    msg = r.json().get("detail", "Error al canjear")
                    QMessageBox.warning(self, "Error", msg)
            except Exception:
                QMessageBox.critical(self, "Error", "No se puede conectar al servidor")

    def nuevo_cliente(self):
        dialog = ClienteDialog(self)
        if dialog.exec():
            datos = dialog.get_datos()
            try:
                r = requests.post(f"{API_URL}/clientes/", json=datos, timeout=5)
                if r.status_code == 200:
                    self.cargar_clientes()
                    QMessageBox.information(self, "✅", "Cliente creado correctamente")
                else:
                    QMessageBox.critical(self, "Error", "No se pudo crear el cliente")
            except Exception:
                QMessageBox.critical(self, "Error", "No se puede conectar al servidor")

    def editar_cliente(self, idx):
        c = self.get_clientes_visibles()[idx]
        dialog = ClienteDialog(self, c)
        if dialog.exec():
            datos = dialog.get_datos()
            try:
                r = requests.put(f"{API_URL}/clientes/{c['id']}", json=datos, timeout=5)
                if r.status_code == 200:
                    self.cargar_clientes()
                else:
                    QMessageBox.critical(self, "Error", "No se pudo actualizar")
            except Exception:
                QMessageBox.critical(self, "Error", "No se puede conectar al servidor")

    def generar_cupon(self, idx):
        c = self.get_clientes_visibles()[idx]

        dialog = QDialog(self)
        dialog.setWindowTitle("🎟️ Generar cupón de descuento")
        dialog.setMinimumWidth(380)
        dialog.setStyleSheet("background: #1a1a2e; color: white;")
        lay = QVBoxLayout(dialog)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)

        lay.addWidget(QLabel(f"Cliente: <b>{c['nombre']}</b>",
            styleSheet="color: white; font-size: 14px;"))

        lay.addWidget(QLabel("Porcentaje de descuento (%):",
            styleSheet="color: #a0a0b0; font-size: 12px;"))
        spin_pct = QDoubleSpinBox()
        spin_pct.setRange(1, 100)
        spin_pct.setValue(10)
        spin_pct.setSuffix(" %")
        spin_pct.setFixedHeight(40)
        spin_pct.setStyleSheet("QDoubleSpinBox { background: #0f3460; border: 1px solid #8e44ad; border-radius: 8px; padding: 6px; color: white; font-size: 14px; }")
        lay.addWidget(spin_pct)

        lay.addWidget(QLabel("PIN del dueño (autorización):",
            styleSheet="color: #a0a0b0; font-size: 12px;"))
        input_pin = QLineEdit()
        input_pin.setEchoMode(QLineEdit.EchoMode.Password)
        input_pin.setMaxLength(6)
        input_pin.setFixedHeight(40)
        input_pin.setStyleSheet("QLineEdit { background: #0f3460; border: 1px solid #e94560; border-radius: 8px; padding: 8px; color: white; font-size: 18px; letter-spacing: 4px; }")
        lay.addWidget(input_pin)

        lbl_err = QLabel("")
        lbl_err.setStyleSheet("color: #e74c3c; font-size: 12px;")
        lay.addWidget(lbl_err)

        btns = QHBoxLayout()
        btn_cancel = QPushButton("Cancelar")
        btn_cancel.setFixedHeight(38)
        btn_cancel.setStyleSheet("QPushButton { background: transparent; color: #a0a0b0; border: 1px solid #a0a0b0; border-radius: 8px; }")
        btn_cancel.clicked.connect(dialog.reject)
        btns.addWidget(btn_cancel)

        btn_ok = QPushButton("🎟️ Generar cupón")
        btn_ok.setFixedHeight(38)
        btn_ok.setStyleSheet("QPushButton { background: #8e44ad; color: white; border-radius: 8px; font-weight: bold; }")
        btns.addWidget(btn_ok)
        lay.addLayout(btns)

        def confirmar():
            pin = input_pin.text().strip()
            pct = spin_pct.value()
            try:
                r = requests.post(
                    f"{API_URL}/clientes/{c['id']}/generar-cupon",
                    json={"porcentaje": pct, "pin_dueno": pin},
                    timeout=5
                )
                if r.status_code == 200:
                    data = r.json()
                    dialog.accept()
                    QMessageBox.information(self, "✅ Cupón generado",
                        f"Cliente: {c['nombre']}\n"
                        f"Código: {data['codigo']}\n"
                        f"Descuento: {data['porcentaje']:.0f}%\n\n"
                        f"Entregá este código al cliente.\nSe usará automáticamente en la próxima compra.")
                    self.cargar_clientes()
                elif r.status_code == 403:
                    lbl_err.setText("❌ PIN incorrecto")
                    input_pin.clear()
                else:
                    lbl_err.setText(f"❌ Error: {r.status_code}")
            except Exception as ex:
                lbl_err.setText(f"❌ Error de conexión: {ex}")

        btn_ok.clicked.connect(confirmar)
        dialog.exec()

    def registrar_fiado(self, idx):
        c = self.get_clientes_visibles()[idx]
        deuda  = float(c.get("deuda_actual", 0))
        limite = float(c.get("limite_credito", 0))

        if limite > 0 and deuda >= limite:
            QMessageBox.warning(self, "⚠️ Límite alcanzado",
                f"{c['nombre']} tiene deuda de ${deuda:,.2f}\n"
                f"Límite de crédito: ${limite:,.2f}\n\n"
                f"No se puede fiar más hasta que pague.")
            return

        dialog = QDialog(self)
        dialog.setWindowTitle(f"💸 Fiar a {c['nombre']}")
        dialog.setMinimumWidth(320)
        dialog.setStyleSheet("background-color: #1a1a2e; color: white;")
        lay = QVBoxLayout(dialog)
        lay.setSpacing(10)

        lbl = QLabel(f"Deuda actual: ${deuda:,.2f}")
        lbl.setStyleSheet("color: #e94560; font-size: 14px; font-weight: bold;")
        lay.addWidget(lbl)

        lbl2 = QLabel("Monto a fiar ($):")
        lbl2.setStyleSheet("color: #a0a0b0; font-size: 13px;")
        lay.addWidget(lbl2)

        input_monto = QLineEdit()
        input_monto.setFixedHeight(44)
        input_monto.setStyleSheet("QLineEdit { background: #0f3460; border: 1px solid #e94560; border-radius: 8px; padding: 10px; color: white; font-size: 16px; }")
        lay.addWidget(input_monto)

        lbl3 = QLabel("Descripción:")
        lbl3.setStyleSheet("color: #a0a0b0; font-size: 13px;")
        lay.addWidget(lbl3)

        input_desc = QLineEdit()
        input_desc.setFixedHeight(40)
        input_desc.setStyleSheet("QLineEdit { background: #0f3460; border: 1px solid #e94560; border-radius: 8px; padding: 8px; color: white; font-size: 14px; }")
        lay.addWidget(input_desc)

        btns = QHBoxLayout()
        btn_c = QPushButton("Cancelar")
        btn_c.setFixedHeight(40)
        btn_c.setStyleSheet("QPushButton { background: transparent; color: #a0a0b0; border: 1px solid #a0a0b0; border-radius: 8px; }")
        btn_c.clicked.connect(dialog.reject)
        btns.addWidget(btn_c)

        btn_ok = QPushButton("✅ Registrar fiado")
        btn_ok.setFixedHeight(40)
        btn_ok.setStyleSheet("QPushButton { background: #e94560; color: white; border-radius: 8px; font-size: 14px; font-weight: bold; }")
        btns.addWidget(btn_ok)
        lay.addLayout(btns)

        def confirmar():
            btn_ok.setEnabled(False)
            try:
                monto = float(input_monto.text().strip().replace(".", "").replace(",", "."))
            except ValueError:
                btn_ok.setEnabled(True)
                QMessageBox.warning(dialog, "Error", "Ingresá un monto válido")
                return
            if monto <= 0:
                btn_ok.setEnabled(True)
                QMessageBox.warning(dialog, "Error", "El monto debe ser mayor a cero")
                return
            if limite > 0 and (deuda + monto) > limite:
                btn_ok.setEnabled(True)
                QMessageBox.warning(dialog, "⚠️ Límite",
                    f"Este fiado supera el límite de crédito de {_p(limite)}")
                return
            try:
                r = requests.post(f"{API_URL}/fiados/", json={
                    "cliente_id": c["id"],
                    "monto": monto,
                    "descripcion": input_desc.text().strip() or "Fiado"
                }, timeout=5)
                if r.status_code == 200:
                    self.cargar_clientes()
                    dialog.accept()
                    QMessageBox.information(self, "✅", f"Fiado registrado: {_p(monto)}")
                else:
                    btn_ok.setEnabled(True)
                    QMessageBox.warning(dialog, "Error", r.json().get("detail", "No se pudo registrar"))
            except Exception:
                btn_ok.setEnabled(True)
                QMessageBox.critical(dialog, "Error", "No se puede conectar")

        btn_ok.clicked.connect(confirmar)
        input_monto.returnPressed.connect(confirmar)
        dialog.exec()

    def registrar_pago_cliente(self, idx):
        c = self.get_clientes_visibles()[idx]
        deuda = float(c.get("deuda_actual", 0))
        if deuda <= 0:
            QMessageBox.information(self, "Sin deuda", f"{c['nombre']} no tiene deuda pendiente.")
            return

        dialog = QDialog(self)
        dialog.setWindowTitle(f"💰 Pago de {c['nombre']}")
        dialog.setMinimumWidth(320)
        dialog.setStyleSheet("background-color: #1a1a2e; color: white;")
        lay = QVBoxLayout(dialog)
        lay.setSpacing(10)
        lay.setContentsMargins(20, 18, 20, 18)

        lbl = QLabel(f"Deuda total: {_p(deuda)}")
        lbl.setStyleSheet("color: #e94560; font-size: 14px; font-weight: bold;")
        lay.addWidget(lbl)

        lbl_met = QLabel("Método de pago:")
        lbl_met.setStyleSheet("color: #a0a0b0; font-size: 13px;")
        lay.addWidget(lbl_met)
        combo_metodo = QComboBox()
        combo_metodo.addItems(["💵 Efectivo", "🏦 Transferencia", "📱 QR / Mercado Pago", "🏧 Débito", "💳 Tarjeta"])
        combo_metodo.setFixedHeight(38)
        combo_metodo.setStyleSheet("QComboBox { background: #0f3460; border: 1px solid #a0a0b0; border-radius: 8px; padding: 6px 10px; color: white; } QComboBox::drop-down { border: none; }")
        lay.addWidget(combo_metodo)

        lbl2 = QLabel("Monto a pagar ($):")
        lbl2.setStyleSheet("color: #a0a0b0; font-size: 13px;")
        lay.addWidget(lbl2)

        input_monto = QLineEdit()
        input_monto.setPlaceholderText(f"{deuda:.2f}")
        input_monto.setFixedHeight(44)
        input_monto.setStyleSheet("QLineEdit { background: #0f3460; border: 1px solid #27ae60; border-radius: 8px; padding: 10px; color: white; font-size: 16px; }")
        lay.addWidget(input_monto)

        btns = QHBoxLayout()
        btn_c = QPushButton("Cancelar")
        btn_c.setFixedHeight(40)
        btn_c.setStyleSheet("QPushButton { background: transparent; color: #a0a0b0; border: 1px solid #a0a0b0; border-radius: 8px; }")
        btn_c.clicked.connect(dialog.reject)
        btns.addWidget(btn_c)

        btn_ok = QPushButton("💰 Registrar pago")
        btn_ok.setFixedHeight(40)
        btn_ok.setStyleSheet("QPushButton { background: #27ae60; color: white; border-radius: 8px; font-size: 14px; font-weight: bold; }")
        btns.addWidget(btn_ok)
        lay.addLayout(btns)

        def confirmar():
            btn_ok.setEnabled(False)
            txt = input_monto.text().strip()
            try:
                monto_pago = float(txt.replace(".", "").replace(",", ".")) if txt else deuda
            except ValueError:
                btn_ok.setEnabled(True)
                QMessageBox.warning(dialog, "Error", "Ingresá un monto válido")
                return
            if monto_pago <= 0:
                btn_ok.setEnabled(True)
                QMessageBox.warning(dialog, "Error", "El monto debe ser mayor a cero")
                return
            try:
                r_f = requests.get(f"{API_URL}/fiados/cliente/{c['id']}", timeout=5)
                if r_f.status_code != 200:
                    btn_ok.setEnabled(True)
                    QMessageBox.critical(dialog, "Error", "No se pudieron obtener los fiados")
                    return
                fiados = sorted(
                    [f for f in r_f.json() if f.get("estado") != "pagado" and float(f.get("saldo", 0)) > 0],
                    key=lambda f: f.get("id", 0)
                )
                _metodo_map = {"💵 Efectivo": "efectivo", "🏦 Transferencia": "transferencia",
                               "📱 QR / Mercado Pago": "mercadopago_qr",
                               "🏧 Débito": "debito", "💳 Tarjeta": "tarjeta"}
                metodo_pago = _metodo_map.get(combo_metodo.currentText(), "efectivo")
                usuario_id = self.usuario_actual.get("id", 1)
                restante = monto_pago
                errores = 0
                for fiado in fiados:
                    if restante <= 0:
                        break
                    pago = min(restante, float(fiado.get("saldo", 0)))
                    try:
                        rp = requests.post(f"{API_URL}/fiados/pagar", json={
                            "fiado_id": fiado["id"],
                            "usuario_id": usuario_id,
                            "monto": pago,
                            "metodo": metodo_pago,
                        }, timeout=5)
                        if rp.status_code == 200:
                            restante -= pago
                        else:
                            errores += 1
                    except Exception:
                        errores += 1
                self.cargar_clientes()
                dialog.accept()
                msg = f"Pago de {_p(monto_pago)} registrado para {c['nombre']}"
                if errores:
                    msg += f"\n⚠️ {errores} cuota(s) no se pudieron registrar"
                QMessageBox.information(self, "✅ Pago registrado", msg)
            except Exception as ex:
                btn_ok.setEnabled(True)
                QMessageBox.critical(dialog, "Error", f"No se pudo registrar el pago\n{str(ex)}")

        btn_ok.clicked.connect(confirmar)
        input_monto.returnPressed.connect(confirmar)
        dialog.exec()

    def eliminar_cliente(self, cid):
        resp = QMessageBox.question(self, "Eliminar",
            "¿Eliminar este cliente?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if resp == QMessageBox.StandardButton.Yes:
            try:
                r = requests.delete(f"{API_URL}/clientes/{cid}", timeout=5)
                if r.status_code == 200:
                    self.cargar_clientes()
            except Exception:
                QMessageBox.critical(self, "Error", "No se puede conectar al servidor")

    def get_clientes_visibles(self):
        return self._clientes_visibles

    def _enviar_wa_individual(self, idx):
        from ui.pantallas.whatsapp_ticket import servidor_activo, enviar_ticket_whatsapp
        c = self.get_clientes_visibles()[idx]
        tel = c.get("telefono", "")
        if not tel:
            QMessageBox.warning(self, "Sin teléfono", f"{c['nombre']} no tiene teléfono registrado.")
            return
        if not servidor_activo():
            QMessageBox.warning(self, "WhatsApp inactivo", "El servidor de WhatsApp no está corriendo.")
            return

        dialog = QDialog(self)
        dialog.setWindowTitle(f"📲 Mensaje a {c['nombre']}")
        dialog.setMinimumWidth(420)
        dialog.setStyleSheet(f"background: {_BG}; color: {_TXT};")
        lay = QVBoxLayout(dialog)
        lay.setSpacing(12)
        lay.setContentsMargins(20, 18, 20, 18)

        lbl = QLabel(f"Para: <b>{c['nombre']}</b> — {tel}")
        lbl.setStyleSheet(f"color: {_TXT}; font-size: 14px;")
        lay.addWidget(lbl)

        txt = QTextEdit()
        txt.setPlaceholderText("Escribí tu mensaje...")
        txt.setMinimumHeight(120)
        txt.setStyleSheet(f"QTextEdit {{ background: {_CARD}; border: 1.5px solid {_BOR}; border-radius: 8px; padding: 8px; color: {_TXT}; font-size: 14px; }}")
        lay.addWidget(txt)

        btns = QHBoxLayout()
        btn_c = QPushButton("Cancelar")
        btn_c.setFixedHeight(38)
        btn_c.setStyleSheet(f"QPushButton {{ background: transparent; color: {_MUT}; border: 1.5px solid {_BOR}; border-radius: 8px; padding: 0 16px; }}")
        btn_c.clicked.connect(dialog.reject)
        btn_env = QPushButton("📲 Enviar")
        btn_env.setFixedHeight(38)
        btn_env.setStyleSheet("QPushButton { background: #25D366; color: white; border-radius: 8px; font-weight: bold; padding: 0 16px; } QPushButton:hover { background: #128C7E; }")
        btns.addWidget(btn_c)
        btns.addWidget(btn_env)
        lay.addLayout(btns)

        def enviar():
            msg = txt.toPlainText().strip()
            if not msg:
                return
            ok, resp = enviar_ticket_whatsapp(tel, msg)
            if ok:
                dialog.accept()
                QMessageBox.information(self, "✅ Enviado", f"Mensaje enviado a {c['nombre']}")
            else:
                QMessageBox.warning(dialog, "Error al enviar", resp)

        btn_env.clicked.connect(enviar)
        dialog.exec()

    def _difusion_wa(self):
        import time
        import base64
        import mimetypes
        from ui.pantallas.whatsapp_ticket import servidor_activo, enviar_ticket_whatsapp
        if not servidor_activo():
            QMessageBox.warning(self, "WhatsApp inactivo", "El servidor de WhatsApp no está corriendo.")
            return
        try:
            r = requests.get(f"{API_URL}/clientes/contactos-wa", timeout=5)
            contactos = [c for c in r.json() if c.get("telefono")] if r.status_code == 200 else []
        except Exception:
            QMessageBox.critical(self, "Error", "No se pudo obtener los contactos")
            return
        if not contactos:
            QMessageBox.information(self, "Sin contactos", "No hay contactos WA con teléfono registrado.")
            return

        imagenes_paths = []

        dialog = QDialog(self)
        dialog.setWindowTitle("📢 Difusión WhatsApp")
        dialog.setMinimumWidth(500)
        dialog.setStyleSheet(f"background: {_BG}; color: {_TXT};")
        lay = QVBoxLayout(dialog)
        lay.setSpacing(12)
        lay.setContentsMargins(20, 18, 20, 18)

        lbl_info = QLabel(f"📱 Se enviará a <b>{len(contactos)}</b> contactos WA")
        lbl_info.setStyleSheet(f"color: {_TXT}; font-size: 14px;")
        lay.addWidget(lbl_info)

        txt = QTextEdit()
        txt.setPlaceholderText("Escribí el mensaje de presentación...")
        txt.setMinimumHeight(120)
        txt.setStyleSheet(f"QTextEdit {{ background: {_CARD}; border: 1.5px solid {_BOR}; border-radius: 8px; padding: 8px; color: {_TXT}; font-size: 14px; }}")
        txt.setPlainText(
            "Hola! 👋 Somos *San Valentín Autoservicio*, tu almacén de Di Paola 480, Palmira.\n\n"
            "Te enviamos nuestras ofertas de temporada. 🎄\n\n"
            "¡Felices Fiestas!"
        )
        lay.addWidget(txt)

        lbl_img = QLabel("📎 Imágenes adjuntas (opcional):")
        lbl_img.setStyleSheet(f"color: {_TXT}; font-size: 13px; font-weight: bold;")
        lay.addWidget(lbl_img)

        lista_imgs = QListWidget()
        lista_imgs.setMaximumHeight(90)
        lista_imgs.setStyleSheet(f"QListWidget {{ background: {_CARD}; border: 1.5px solid {_BOR}; border-radius: 8px; color: {_TXT}; font-size: 12px; }}")
        lay.addWidget(lista_imgs)

        btns_img = QHBoxLayout()
        btn_add_img = QPushButton("➕ Agregar imágenes")
        btn_add_img.setFixedHeight(32)
        btn_add_img.setStyleSheet(f"QPushButton {{ background: {_CARD}; color: {_TXT}; border: 1.5px solid {_BOR}; border-radius: 7px; padding: 0 12px; }} QPushButton:hover {{ border-color: #25D366; }}")
        btn_rem_img = QPushButton("🗑 Quitar seleccionada")
        btn_rem_img.setFixedHeight(32)
        btn_rem_img.setStyleSheet(f"QPushButton {{ background: {_CARD}; color: {_MUT}; border: 1.5px solid {_BOR}; border-radius: 7px; padding: 0 12px; }}")
        btns_img.addWidget(btn_add_img)
        btns_img.addWidget(btn_rem_img)
        lay.addLayout(btns_img)

        def agregar_imagenes():
            paths, _ = QFileDialog.getOpenFileNames(
                dialog, "Seleccionar imágenes", "",
                "Imágenes (*.jpg *.jpeg *.png *.gif *.webp)"
            )
            for p in paths:
                if p not in imagenes_paths:
                    imagenes_paths.append(p)
                    item = QListWidgetItem(p.split("/")[-1].split("\\")[-1])
                    item.setToolTip(p)
                    lista_imgs.addItem(item)

        def quitar_imagen():
            row = lista_imgs.currentRow()
            if row >= 0:
                imagenes_paths.pop(row)
                lista_imgs.takeItem(row)

        btn_add_img.clicked.connect(agregar_imagenes)
        btn_rem_img.clicked.connect(quitar_imagen)

        lbl_estado = QLabel("")
        lbl_estado.setStyleSheet(f"color: {_MUT}; font-size: 12px;")
        lay.addWidget(lbl_estado)

        barra = QProgressBar()
        barra.setRange(0, len(contactos))
        barra.setValue(0)
        barra.setVisible(False)
        barra.setFixedHeight(12)
        barra.setStyleSheet(f"QProgressBar {{ border-radius: 6px; background: {_CARD}; border: none; }} QProgressBar::chunk {{ background: #25D366; border-radius: 6px; }}")
        lay.addWidget(barra)

        btns = QHBoxLayout()
        btn_c = QPushButton("Cancelar")
        btn_c.setFixedHeight(38)
        btn_c.setStyleSheet(f"QPushButton {{ background: transparent; color: {_MUT}; border: 1.5px solid {_BOR}; border-radius: 8px; padding: 0 16px; }}")
        btn_c.clicked.connect(dialog.reject)
        btn_env = QPushButton(f"📢 Enviar a {len(contactos)} contactos")
        btn_env.setFixedHeight(38)
        btn_env.setStyleSheet("QPushButton { background: #075E54; color: white; border-radius: 8px; font-weight: bold; padding: 0 16px; } QPushButton:hover { background: #128C7E; }")
        btns.addWidget(btn_c)
        btns.addWidget(btn_env)
        lay.addLayout(btns)

        def _enviar_imagen(telefono, path, caption=""):
            try:
                mime = mimetypes.guess_type(path)[0] or "image/jpeg"
                with open(path, "rb") as f:
                    data_b64 = base64.b64encode(f.read()).decode()
                nombre = path.split("/")[-1].split("\\")[-1]
                r2 = requests.post(
                    "http://127.0.0.1:3001/send-file",
                    json={"phone": telefono, "filename": nombre, "mimetype": mime, "data": data_b64, "caption": caption},
                    timeout=30
                )
                return r2.status_code == 200
            except Exception:
                return False

        def enviar():
            msg = txt.toPlainText().strip()
            if not msg and not imagenes_paths:
                QMessageBox.warning(dialog, "Error", "Escribí un mensaje o agregá imágenes primero")
                return
            btn_env.setEnabled(False)
            btn_c.setEnabled(False)
            txt.setEnabled(False)
            btn_add_img.setEnabled(False)
            btn_rem_img.setEnabled(False)
            barra.setVisible(True)
            enviados = errores = 0
            for i, c in enumerate(contactos):
                lbl_estado.setText(f"Enviando a {c['nombre']}... ({i + 1}/{len(contactos)})")
                QApplication.processEvents()
                if imagenes_paths:
                    # Primera imagen lleva el texto como caption
                    ok = _enviar_imagen(c["telefono"], imagenes_paths[0], caption=msg)
                    if ok:
                        enviados += 1
                        for img_path in imagenes_paths[1:]:
                            time.sleep(1)
                            _enviar_imagen(c["telefono"], img_path, caption="")
                    else:
                        errores += 1
                else:
                    ok, _ = enviar_ticket_whatsapp(c["telefono"], msg)
                    if ok:
                        enviados += 1
                    else:
                        errores += 1
                barra.setValue(i + 1)
                QApplication.processEvents()
                if i < len(contactos) - 1:
                    time.sleep(3)
            lbl_estado.setText(
                f"✅ Enviado a {enviados}/{len(contactos)}" +
                (f"  —  ❌ {errores} con error" if errores else "")
            )
            lbl_estado.setStyleSheet("color: #25D366; font-size: 12px; font-weight: bold;")
            btn_c.setEnabled(True)
            btn_c.setText("Cerrar")

        btn_env.clicked.connect(enviar)
        dialog.exec()

