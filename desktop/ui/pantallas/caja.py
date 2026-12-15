import requests
import threading
import smtplib
import json
import os
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                              QPushButton, QLineEdit, QFrame, QMessageBox,
                              QTableWidget, QTableWidgetItem, QHeaderView,
                              QDialog, QComboBox, QScrollArea, QSizePolicy,
                              QSpinBox, QCheckBox, QDateEdit)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QDate
from PyQt6.QtGui import QFont
from datetime import datetime

# ─── Config de email ─────────────────────────────────────────────────────────
EMAIL_CONFIG_PATH = os.path.join(os.path.expanduser("~"), "JuanaCash_Data", "email_config.json")

def leer_email_config():
    try:
        if os.path.exists(EMAIL_CONFIG_PATH):
            with open(EMAIL_CONFIG_PATH) as f:
                return json.load(f)
    except Exception:
        pass
    return {
        "smtp_user": "",
        "smtp_pass": "",
        "destinatarios": ["milenamondaca17@gmail.com"],
        "habilitado": False
    }

def guardar_email_config(cfg):
    try:
        os.makedirs(os.path.dirname(EMAIL_CONFIG_PATH), exist_ok=True)
        with open(EMAIL_CONFIG_PATH, "w") as f:
            json.dump(cfg, f, indent=2)
    except Exception:
        pass

def enviar_email_cierre(asunto, cuerpo):
    """Envía el resumen de cierre por email. Corre en thread."""
    def _send():
        cfg = leer_email_config()
        if not cfg.get("habilitado") or not cfg.get("smtp_user") or not cfg.get("smtp_pass"):
            return
        try:
            destinatarios = cfg.get("destinatarios", ["milenamondaca17@gmail.com"])
            for dest in destinatarios:
                msg = MIMEMultipart()
                msg["From"]    = cfg["smtp_user"]
                msg["To"]      = dest
                msg["Subject"] = asunto
                msg.attach(MIMEText(cuerpo, "plain", "utf-8"))
                with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=10) as s:
                    s.login(cfg["smtp_user"], cfg["smtp_pass"])
                    s.send_message(msg)
            print(f"[EMAIL OK] Cierre enviado a {destinatarios}")
        except Exception as e:
            print(f"[EMAIL ERROR] {e}")
    threading.Thread(target=_send, daemon=True).start()

API_URL = "http://127.0.0.1:8000"

def _p(v):
    """Precio en formato argentino: $10.000"""
    return f"${float(v):,.0f}".replace(",", ".")

from ui.theme import get_tema as _get_tema, TEMAS, guardar_tema
_T = _get_tema()

BG_MAIN  = _T["bg_app"]
BG_CARD  = _T["bg_card"]
BORDER   = _T["border"]
TEXT_MAIN  = _T["text_main"]
TEXT_MUTED = _T["text_muted"]
PRIMARY    = _T["primary"]
DANGER     = _T["danger"]
SUCCESS    = _T["success"]
WARNING    = _T["warning"]

class AnularDialog(QDialog):
    def __init__(self, parent=None, ticket=""):
        super().__init__(parent)
        self.setWindowTitle(f"🚫 Anular ticket {ticket}")
        self.setMinimumWidth(400)
        self.setStyleSheet(f"background-color: {BG_CARD}; color: {TEXT_MAIN};")
        self.setup_ui(ticket)

    def setup_ui(self, ticket):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(24, 24, 24, 24)
        lbl = QLabel(f"⚠️ Anular ticket #{ticket}")
        lbl.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))
        lbl.setStyleSheet(f"color: {DANGER}; background: transparent;")
        layout.addWidget(lbl)
        lbl2 = QLabel("Esta acción devuelve el stock y no puede deshacerse.")
        lbl2.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px; background: transparent;")
        layout.addWidget(lbl2)
        lbl_m = QLabel("Motivo de anulación:")
        lbl_m.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 13px; background: transparent;")
        layout.addWidget(lbl_m)
        self.combo_motivo = QComboBox()
        self.combo_motivo.addItems(["Error de carga", "Producto devuelto", "Error de precio", "Solicitud del cliente", "Otro"])
        self.combo_motivo.setFixedHeight(42)
        layout.addWidget(self.combo_motivo)
        lbl_p = QLabel("Contraseña de admin o encargado:")
        lbl_p.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 13px; background: transparent;")
        layout.addWidget(lbl_p)
        self.input_password = QLineEdit()
        self.input_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.input_password.setFixedHeight(44)
        layout.addWidget(self.input_password)
        btns = QHBoxLayout()
        btn_c = QPushButton("Cancelar")
        btn_c.setFixedHeight(40)
        btn_c.setStyleSheet(f"QPushButton {{ background: transparent; color: {TEXT_MUTED}; border: 3px solid {BORDER}; border-radius: 8px; font-weight: bold; }} QPushButton:hover {{ background: {BG_MAIN}; }}")
        btn_c.clicked.connect(self.reject)
        btns.addWidget(btn_c)
        btn_ok = QPushButton("🚫 Confirmar anulación")
        btn_ok.setFixedHeight(40)
        btn_ok.setStyleSheet(f"QPushButton {{ background: {DANGER}; color: white; border-radius: 8px; font-size: 14px; font-weight: bold; }} QPushButton:hover {{ background: #b91c1c; }}")
        btn_ok.clicked.connect(self.accept)
        btns.addWidget(btn_ok)
        layout.addLayout(btns)


class CajaScreen(QWidget):
    def __init__(self):
        super().__init__()
        self.turno_actual = None
        self.usuario_id = 1
        self.nombre_cajero = ""
        self.ventas_data = []
        self._pagos_empleados_guardados = []
        self.setup_ui()
        self._timer_refresh = QTimer(self)
        self._timer_refresh.setInterval(10000)  # 10 segundos
        self._timer_refresh.timeout.connect(self.actualizar_ventas)

    def set_usuario(self, usuario):
        nuevo_id = usuario.get("id", 1)
        if nuevo_id != self.usuario_id:
            # Cambió de empleado — resetear turno para que cargue el del nuevo usuario
            self.turno_actual = None
            self.lbl_estado.setText("⚪ Caja cerrada")
            self.lbl_estado.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 15px; font-weight: bold;")
            self._card_barra.setStyleSheet(f"background: {DANGER}; border-radius: 4px;")
            self.lbl_apertura.setText("")
            self.lbl_total_caja.setText("Total acumulado: $0")
            self.lbl_ef_caja.setText("💵 Efectivo en caja: —")
            self.btn_abrir.setEnabled(True)
            self.btn_cerrar.setEnabled(False)
            self.btn_aporte.setEnabled(False)
            for lbl in self.cards_metodo.values():
                lbl.setText("$0")
            self.tabla.setRowCount(0)
        self.usuario_id = nuevo_id
        self.nombre_cajero = usuario.get("nombre", "")

    def setup_ui(self):
        self.setStyleSheet(f"background-color: {BG_MAIN}; color: {TEXT_MAIN};")
        from PyQt6.QtWidgets import QGridLayout

        _outer = QVBoxLayout(self)
        _outer.setContentsMargins(0, 0, 0, 0)
        _outer.setSpacing(0)
        _scroll = QScrollArea()
        _scroll.setWidgetResizable(True)
        _scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        _scroll.setStyleSheet(f"""
            QScrollArea {{ border: none; background: {BG_MAIN}; }}
            QScrollBar:vertical {{ width: 6px; background: transparent; border-radius: 3px; }}
            QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 3px; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
        """)
        _cont = QWidget()
        _cont.setStyleSheet(f"background: {BG_MAIN};")
        root = QVBoxLayout(_cont)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(14)
        _scroll.setWidget(_cont)
        _outer.addWidget(_scroll)

        titulo = QLabel("🏧 Caja")
        titulo.setFont(QFont("Segoe UI", 20, QFont.Weight.Bold))
        titulo.setStyleSheet(f"color: {TEXT_MAIN}; background: transparent;")
        root.addWidget(titulo)

        body = QHBoxLayout()
        body.setSpacing(16)
        body.setContentsMargins(0, 0, 0, 0)

        # ── PANEL IZQUIERDO (300px) ───────────────────────────────────
        left = QWidget()
        left.setFixedWidth(300)
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(10)

        # Card estado
        self.card_estado = QFrame()
        self.card_estado.setStyleSheet(f"QFrame {{ background: {BG_CARD}; border-radius: 14px; border: 3px solid {BORDER}; }}")
        outer_card = QHBoxLayout(self.card_estado)
        outer_card.setContentsMargins(0, 0, 0, 0)
        outer_card.setSpacing(0)
        self._card_barra = QFrame()
        self._card_barra.setFixedWidth(6)
        self._card_barra.setStyleSheet(f"background: {DANGER}; border-radius: 4px;")
        outer_card.addWidget(self._card_barra)
        card_vlay = QVBoxLayout()
        card_vlay.setContentsMargins(14, 12, 14, 12)
        card_vlay.setSpacing(3)
        outer_card.addLayout(card_vlay)
        self.lbl_estado = QLabel("⚪ Caja cerrada")
        self.lbl_estado.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
        self.lbl_estado.setStyleSheet(f"color: {TEXT_MUTED};")
        card_vlay.addWidget(self.lbl_estado)
        self.lbl_total_caja = QLabel("Total: $0")
        self.lbl_total_caja.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
        self.lbl_total_caja.setStyleSheet(f"color: {DANGER};")
        card_vlay.addWidget(self.lbl_total_caja)
        self.lbl_ef_caja = QLabel("💵 Efectivo en caja: —")
        self.lbl_ef_caja.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        self.lbl_ef_caja.setStyleSheet("color: #16a34a;")
        card_vlay.addWidget(self.lbl_ef_caja)
        self.lbl_apertura = QLabel("")
        self.lbl_apertura.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px;")
        card_vlay.addWidget(self.lbl_apertura)
        left_layout.addWidget(self.card_estado)

        # Desglose métodos — grid 3 filas × 2 columnas
        desglose_frame = QFrame()
        desglose_frame.setStyleSheet(f"QFrame {{ background: {BG_CARD}; border-radius: 12px; border: 3px solid {BORDER}; }}")
        dsg_grid = QGridLayout(desglose_frame)
        dsg_grid.setContentsMargins(10, 8, 10, 8)
        dsg_grid.setSpacing(6)
        self.cards_metodo = {}
        metodos = [
            ("💵", "Efectivo",   "efectivo",       "#16a34a"),
            ("🏧", "Débito",     "debito",          "#10b981"),
            ("💳", "Tarjeta",    "tarjeta",         "#2563eb"),
            ("📱", "QR / MP",    "mercadopago_qr",  "#0284c7"),
            ("🏦", "Transf.",    "transferencia",   "#7c3aed"),
            ("💸", "Fiado",      "fiado",           "#dc2626"),
        ]
        for i, (icono, nombre, key, color) in enumerate(metodos):
            row, col = divmod(i, 2)
            card = QFrame()
            card.setStyleSheet(f"QFrame {{ background: {BG_MAIN}; border-radius: 8px; border-left: 3px solid {color}; }}")
            c_lay = QVBoxLayout(card)
            c_lay.setContentsMargins(8, 6, 8, 6)
            c_lay.setSpacing(1)
            lbl_n = QLabel(f"{icono} {nombre}")
            lbl_n.setStyleSheet(f"color: {color}; font-size: 10px; font-weight: bold; background: transparent;")
            c_lay.addWidget(lbl_n)
            lbl_v = QLabel("$0")
            lbl_v.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
            lbl_v.setStyleSheet(f"color: {color}; background: transparent;")
            c_lay.addWidget(lbl_v)
            dsg_grid.addWidget(card, row, col)
            self.cards_metodo[key] = lbl_v
        left_layout.addWidget(desglose_frame)

        BTN_H = 36

        def _btn(texto, color_bg, slot, enabled=True):
            b = QPushButton(texto)
            b.setFixedHeight(BTN_H)
            b.setStyleSheet(
                f"QPushButton {{ background: {color_bg}; color: white; border-radius: 8px; "
                f"padding: 0 8px; font-size: 12px; font-weight: bold; }} "
                f"QPushButton:hover {{ opacity: 0.85; }} "
                f"QPushButton:disabled {{ background: {BORDER}; color: {TEXT_MUTED}; }}"
            )
            b.clicked.connect(slot)
            b.setEnabled(enabled)
            return b

        def _sec_label(texto):
            lbl = QLabel(texto)
            lbl.setStyleSheet(
                f"color: {TEXT_MUTED}; font-size: 10px; font-weight: bold; "
                f"letter-spacing: 1px; background: transparent; padding: 2px 0;"
            )
            return lbl

        # Sección TURNO
        sec_turno = QFrame()
        sec_turno.setStyleSheet(f"QFrame {{ background: {BG_CARD}; border-radius: 10px; border: 2px solid {BORDER}; }}")
        st_lay = QVBoxLayout(sec_turno)
        st_lay.setContentsMargins(12, 8, 12, 10)
        st_lay.setSpacing(6)
        st_lay.addWidget(_sec_label("TURNO"))
        row_monto = QHBoxLayout()
        row_monto.setSpacing(6)
        lbl_monto = QLabel("Inicio $")
        lbl_monto.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px; background: transparent;")
        row_monto.addWidget(lbl_monto)
        self.input_monto = QLineEdit()
        self.input_monto.setPlaceholderText("5000")
        self.input_monto.setFixedHeight(BTN_H)
        self.input_monto.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        row_monto.addWidget(self.input_monto, 1)
        st_lay.addLayout(row_monto)
        self.btn_abrir  = _btn("🔓 Abrir caja",  SUCCESS, self.abrir_caja)
        self.btn_cerrar = _btn("🔒 Cerrar caja", DANGER,  self.cerrar_caja, enabled=False)
        st_lay.addWidget(self.btn_abrir)
        st_lay.addWidget(self.btn_cerrar)
        left_layout.addWidget(sec_turno)

        # Sección MOVIMIENTOS
        sec_mov = QFrame()
        sec_mov.setStyleSheet(f"QFrame {{ background: {BG_CARD}; border-radius: 10px; border: 2px solid {BORDER}; }}")
        sm_lay = QVBoxLayout(sec_mov)
        sm_lay.setContentsMargins(12, 8, 12, 10)
        sm_lay.setSpacing(6)
        sm_lay.addWidget(_sec_label("MOVIMIENTOS"))
        btn_gasto    = _btn("💸 Gasto",    "#7c3aed", self.registrar_gasto)
        btn_retiro   = _btn("💰 Retiro",   "#dc2626", self.registrar_retiro)
        self.btn_aporte = _btn("💰 Aporte", "#b45309", self.registrar_aporte, enabled=False)
        btn_empleados = _btn("👥 Empleados", "#ea580c", self.ver_historial_empleados)
        row_m1 = QHBoxLayout()
        row_m1.setSpacing(6)
        row_m1.addWidget(btn_gasto)
        row_m1.addWidget(btn_retiro)
        sm_lay.addLayout(row_m1)
        row_m2 = QHBoxLayout()
        row_m2.setSpacing(6)
        row_m2.addWidget(self.btn_aporte)
        row_m2.addWidget(btn_empleados)
        sm_lay.addLayout(row_m2)
        left_layout.addWidget(sec_mov)

        # Sección HERRAMIENTAS
        sec_her = QFrame()
        sec_her.setStyleSheet(f"QFrame {{ background: {BG_CARD}; border-radius: 10px; border: 2px solid {BORDER}; }}")
        sh_lay = QVBoxLayout(sec_her)
        sh_lay.setContentsMargins(12, 8, 12, 10)
        sh_lay.setSpacing(6)
        sh_lay.addWidget(_sec_label("HERRAMIENTAS"))
        btn_histef    = _btn("💵 Efectivo", SUCCESS,   self.ver_historial_efectivo)
        btn_email_cfg = _btn("📧 Email",    "#2563eb", self.ver_config_email)
        btn_paleta = QPushButton("🎨 Paleta")
        btn_paleta.setFixedHeight(BTN_H)
        btn_paleta.setStyleSheet(
            f"QPushButton {{ background: {PRIMARY}; color: white; border-radius: 8px; "
            f"padding: 0 8px; font-size: 12px; font-weight: bold; }} "
            f"QPushButton:hover {{ background: {_T['primary_hover']}; }}"
        )
        btn_paleta.clicked.connect(self.elegir_paleta)
        btn_refresh = QPushButton("↻")
        btn_refresh.setFixedSize(36, BTN_H)
        btn_refresh.setFont(QFont("Arial", 16, QFont.Weight.Bold))
        btn_refresh.setToolTip("Actualizar")
        btn_refresh.setStyleSheet(
            f"QPushButton {{ background: #0f766e; color: white; border-radius: 8px; font-size: 18px; font-weight: bold; }} "
            f"QPushButton:hover {{ background: #0d9488; }}"
        )
        btn_refresh.clicked.connect(self.actualizar_ventas)
        row_h1 = QHBoxLayout()
        row_h1.setSpacing(6)
        row_h1.addWidget(btn_histef)
        row_h1.addWidget(btn_email_cfg)
        sh_lay.addLayout(row_h1)
        row_h2 = QHBoxLayout()
        row_h2.setSpacing(6)
        row_h2.addWidget(btn_paleta)
        row_h2.addWidget(btn_refresh)
        sh_lay.addLayout(row_h2)
        left_layout.addWidget(sec_her)

        left_layout.addStretch()
        body.addWidget(left)

        # ── PANEL DERECHO (stretch) ───────────────────────────────────
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(10)

        lbl_resumen = QLabel("Ventas del turno")
        lbl_resumen.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))
        lbl_resumen.setStyleSheet(f"color: {TEXT_MUTED}; background: transparent;")
        right_layout.addWidget(lbl_resumen)

        self.tabla = QTableWidget()
        self.tabla.setColumnCount(9)
        self.tabla.setHorizontalHeaderLabels(["Ticket", "Total", "Método", "Origen", "Estado", "Hora", "Anular", "🖨", "📱"])
        self.tabla.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tabla.setColumnWidth(1, 110)
        self.tabla.setColumnWidth(2, 100)
        self.tabla.setColumnWidth(3, 110)
        self.tabla.setColumnWidth(4, 90)
        self.tabla.setColumnWidth(5, 60)
        self.tabla.setColumnWidth(6, 90)
        self.tabla.setColumnWidth(7, 50)
        self.tabla.setColumnWidth(8, 50)
        self.tabla.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeMode.Fixed)
        self.tabla.horizontalHeader().setSectionResizeMode(7, QHeaderView.ResizeMode.Fixed)
        self.tabla.horizontalHeader().setSectionResizeMode(8, QHeaderView.ResizeMode.Fixed)
        self.tabla.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        right_layout.addWidget(self.tabla, 1)

        sep_h = QFrame()
        sep_h.setFixedHeight(1)
        sep_h.setStyleSheet(f"background: {BORDER}; border: none;")
        right_layout.addWidget(sep_h)

        hdr_hist = QHBoxLayout()
        lbl_hist = QLabel("📋 Historial de cierres")
        lbl_hist.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))
        lbl_hist.setStyleSheet(f"color: {TEXT_MUTED}; background: transparent;")
        hdr_hist.addWidget(lbl_hist)
        hdr_hist.addStretch()
        btn_hist_ref = QPushButton("🔄")
        btn_hist_ref.setFixedSize(32, 32)
        btn_hist_ref.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        btn_hist_ref.setToolTip("Actualizar historial")
        btn_hist_ref.setStyleSheet(
            "QPushButton { background: #0f766e; color: white; border-radius: 8px; font-size: 15px; }"
            "QPushButton:hover { background: #0d9488; }"
        )
        btn_hist_ref.clicked.connect(self.cargar_historial)
        hdr_hist.addWidget(btn_hist_ref)
        right_layout.addLayout(hdr_hist)

        self.tabla_historial = QTableWidget()
        self.tabla_historial.setColumnCount(10)
        self.tabla_historial.setHorizontalHeaderLabels([
            "Cajero", "Apertura", "Cierre",
            "💵 Efectivo", "🏧 Débito", "💳 Tarjeta", "📱 QR/MP", "💸 Fiado",
            "💰 Total", "Ver"
        ])
        self.tabla_historial.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.tabla_historial.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.tabla_historial.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.tabla_historial.setColumnWidth(0, 110)
        self.tabla_historial.setColumnWidth(3, 90)
        self.tabla_historial.setColumnWidth(4, 80)
        self.tabla_historial.setColumnWidth(5, 80)
        self.tabla_historial.setColumnWidth(6, 80)
        self.tabla_historial.setColumnWidth(7, 80)
        self.tabla_historial.setColumnWidth(8, 90)
        self.tabla_historial.setColumnWidth(9, 60)
        self.tabla_historial.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabla_historial.setAlternatingRowColors(True)
        right_layout.addWidget(self.tabla_historial, 1)

        # ── BUSCAR TICKETS POR FECHA ──────────────────────────────────────────
        sep_h2 = QFrame()
        sep_h2.setFixedHeight(1)
        sep_h2.setStyleSheet(f"background: {BORDER}; border: none;")
        right_layout.addWidget(sep_h2)

        hdr_buscar = QHBoxLayout()
        lbl_buscar = QLabel("🗓 Tickets por fecha")
        lbl_buscar.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
        lbl_buscar.setStyleSheet(f"color: {TEXT_MUTED}; background: transparent;")
        hdr_buscar.addWidget(lbl_buscar)
        hdr_buscar.addStretch()

        self.date_picker = QDateEdit()
        self.date_picker.setCalendarPopup(True)
        self.date_picker.setDate(QDate.currentDate())
        self.date_picker.setDisplayFormat("dd/MM/yyyy")
        self.date_picker.setFixedHeight(32)
        self.date_picker.setFixedWidth(130)
        self.date_picker.setStyleSheet(
            f"QDateEdit {{ background: {BG_CARD}; color: {TEXT_MAIN}; border: 1.5px solid {BORDER};"
            f" border-radius: 6px; padding: 2px 6px; font-size: 12px; }}"
        )
        hdr_buscar.addWidget(self.date_picker)

        btn_buscar_fecha = QPushButton("Buscar")
        btn_buscar_fecha.setFixedHeight(32)
        btn_buscar_fecha.setFixedWidth(72)
        btn_buscar_fecha.setStyleSheet(
            "QPushButton { background: #0f3460; color: white; border-radius: 6px;"
            " font-size: 12px; font-weight: bold; border: none; }"
            "QPushButton:hover { background: #1a4a8a; }"
        )
        btn_buscar_fecha.clicked.connect(self._buscar_tickets_fecha)
        hdr_buscar.addWidget(btn_buscar_fecha)
        right_layout.addLayout(hdr_buscar)

        self.lbl_resumen_fecha = QLabel("")
        self.lbl_resumen_fecha.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px; background: transparent;")
        right_layout.addWidget(self.lbl_resumen_fecha)

        self.tabla_tickets_fecha = QTableWidget()
        self.tabla_tickets_fecha.setColumnCount(6)
        self.tabla_tickets_fecha.setHorizontalHeaderLabels(
            ["Ticket", "Hora", "Cajero", "Total", "Método", "Estado"]
        )
        self.tabla_tickets_fecha.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.tabla_tickets_fecha.setColumnWidth(0, 70)
        self.tabla_tickets_fecha.setColumnWidth(1, 58)
        self.tabla_tickets_fecha.setColumnWidth(3, 105)
        self.tabla_tickets_fecha.setColumnWidth(4, 100)
        self.tabla_tickets_fecha.setColumnWidth(5, 85)
        self.tabla_tickets_fecha.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabla_tickets_fecha.setAlternatingRowColors(True)
        self.tabla_tickets_fecha.setMinimumHeight(80)
        right_layout.addWidget(self.tabla_tickets_fecha, 1)

        body.addWidget(right, 1)
        root.addLayout(body, 1)



    def elegir_paleta(self):
        from PyQt6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame
        from PyQt6.QtGui import QFont
        dlg = QDialog(self)
        dlg.setWindowTitle("🎨 Elegir paleta de colores")
        dlg.setMinimumWidth(480)
        dlg.setStyleSheet(f"background: {BG_CARD}; color: {TEXT_MAIN};")
        lay = QVBoxLayout(dlg)
        lay.setSpacing(12)
        lay.setContentsMargins(24, 24, 24, 24)
        titulo = QLabel("🎨 Paleta de colores")
        titulo.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
        titulo.setStyleSheet(f"color: {TEXT_MAIN}; background: transparent;")
        lay.addWidget(titulo)
        sub = QLabel("Elegí un tema. La app se reinicia para aplicarlo.")
        sub.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px; background: transparent; margin-bottom: 8px;")
        lay.addWidget(sub)

        from ui.theme import get_tema_key
        actual = get_tema_key()

        previews = {
            "violeta_calido": ("#7C3AED", "#10B981", "#F5F3FF"),
            "naranja_cielo":  ("#EA580C", "#0EA5E9", "#FFFBF5"),
            "rosa_sage":      ("#DB2777", "#4ADE80", "#FDF2F8"),
            "lila_sol":       ("#9333EA", "#FDE047", "#FAFAF9"),
            "clasico_oscuro": ("#556EE6", "#34C38F", "#050e1a"),
        }

        for key, tema in TEMAS.items():
            colores = previews.get(key, ("#888", "#888", "#fff"))
            fila = QFrame()
            es_actual = (key == actual)
            borde = PRIMARY if es_actual else BORDER
            fila.setStyleSheet(f"QFrame {{ background: {BG_MAIN}; border-radius: 12px; border: 2px solid {borde}; }}")
            fila_lay = QHBoxLayout(fila)
            fila_lay.setContentsMargins(14, 10, 14, 10)
            # Muestra de colores
            for c in colores:
                dot = QFrame()
                dot.setFixedSize(18, 18)
                dot.setStyleSheet(f"background: {c}; border-radius: 9px; border: none;")
                fila_lay.addWidget(dot)
            lbl = QLabel(tema["nombre"])
            lbl.setStyleSheet(f"color: {TEXT_MAIN}; font-size: 14px; font-weight: {'bold' if es_actual else 'normal'}; background: transparent; margin-left: 8px;")
            fila_lay.addWidget(lbl)
            if es_actual:
                lbl_act = QLabel("✓ Activo")
                lbl_act.setStyleSheet(f"color: {SUCCESS}; font-size: 12px; font-weight: bold; background: transparent;")
                fila_lay.addWidget(lbl_act)
            fila_lay.addStretch()
            btn_sel = QPushButton("Aplicar")
            btn_sel.setFixedHeight(32)
            btn_sel.setEnabled(not es_actual)
            btn_sel.setStyleSheet(f"QPushButton {{ background: {PRIMARY}; color: white; border-radius: 6px; font-size: 12px; font-weight: bold; padding: 0 14px; }} QPushButton:disabled {{ background: {BORDER}; color: {TEXT_MUTED}; }} QPushButton:hover {{ background: {_T['primary_hover']}; }}")
            def _aplicar(k=key):
                guardar_tema(k)
                QMessageBox.information(dlg, "Paleta guardada",
                    f"Paleta '{TEMAS[k]['nombre']}' guardada.\nReiniciá la app para aplicarla.")
                dlg.accept()
            btn_sel.clicked.connect(_aplicar)
            fila_lay.addWidget(btn_sel)
            lay.addWidget(fila)

        btn_cerrar = QPushButton("Cerrar")
        btn_cerrar.setFixedHeight(38)
        btn_cerrar.setStyleSheet(f"QPushButton {{ background: {BG_MAIN}; color: {TEXT_MUTED}; border: 3px solid {BORDER}; border-radius: 8px; font-weight: bold; }}")
        btn_cerrar.clicked.connect(dlg.reject)
        lay.addWidget(btn_cerrar)
        dlg.exec()

    def ver_historial_efectivo(self):
        """Dialog con historial de efectivo día a día."""
        dialog = QDialog(self)
        dialog.setWindowTitle("💵 Historial de efectivo por día")
        dialog.setMinimumWidth(820)
        dialog.setMinimumHeight(500)
        dialog.setStyleSheet("background-color: #1a1a2e; color: white;")
        lay = QVBoxLayout(dialog)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(10)

        titulo = QLabel("💵 Historial de efectivo por día — últimos 30 días")
        titulo.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        titulo.setStyleSheet("color: white;")
        lay.addWidget(titulo)

        tabla = QTableWidget()
        tabla.setColumnCount(8)
        tabla.setHorizontalHeaderLabels(["Fecha", "💵 Efectivo", "🏧 Débito", "💳 Tarjeta", "📱 QR/MP", "🏦 Transf.", "💸 Fiado", "💰 Total"])
        tabla.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for col in range(1, 8):
            tabla.setColumnWidth(col, 100)
        tabla.setStyleSheet("QTableWidget { background: #16213e; border: 1px solid #0f3460; border-radius: 8px; gridline-color: #0f3460; } QHeaderView::section { background: #0f3460; color: #a0a0b0; padding: 6px; border: none; } QTableWidgetItem { color: white; padding: 6px; }")
        tabla.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        lay.addWidget(tabla)

        lbl_estado = QLabel("⏳ Cargando...")
        lbl_estado.setStyleSheet("color: #94A3B8; font-size: 12px;")
        lay.addWidget(lbl_estado)

        btn_cerrar = QPushButton("Cerrar")
        btn_cerrar.setFixedHeight(38)
        btn_cerrar.setStyleSheet("QPushButton { background: #0f3460; color: white; border-radius: 8px; padding: 0 20px; }")
        btn_cerrar.clicked.connect(dialog.accept)
        lay.addWidget(btn_cerrar)

        _dialog_abierto = [True]
        dialog.finished.connect(lambda _: _dialog_abierto.__setitem__(0, False))

        def cargar():
            try:
                r = requests.get(f"{API_URL}/caja/historial-efectivo?dias=30", timeout=5)
                datos = r.json() if r.status_code == 200 else []
            except Exception:
                datos = []
            if _dialog_abierto[0]:
                QTimer.singleShot(0, lambda d=datos: _aplicar_historial(d))

        def _aplicar_historial(datos):
            if not _dialog_abierto[0]:
                return
            tabla.setRowCount(0)
            colores = ["white", "#27ae60", "#3498db", "#009ee3", "#9b59b6", "#e74c3c", "#f39c12"]
            for d in datos:
                row = tabla.rowCount()
                tabla.insertRow(row)
                vals = [
                    d.get("fecha", ""),
                    f"${float(d.get('efectivo', 0)):,.0f}",
                    f"${float(d.get('debito', 0)):,.0f}",
                    f"${float(d.get('tarjeta', 0)):,.0f}",
                    f"${float(d.get('mercadopago_qr', 0)):,.0f}",
                    f"${float(d.get('transferencia', 0)):,.0f}",
                    f"${float(d.get('fiado', 0)):,.0f}",
                    f"${float(d.get('total', 0)):,.0f}",
                ]
                for col, (val, color) in enumerate(zip(vals, colores)):
                    item = QTableWidgetItem(str(val))
                    item.setForeground(__import__('PyQt6.QtGui', fromlist=['QColor']).QColor(color))
                    tabla.setItem(row, col, item)
            lbl_estado.setText(f"✅ {len(datos)} día(s) con ventas" if datos else "Sin datos aún")

        threading.Thread(target=cargar, daemon=True).start()
        dialog.exec()

    def ver_historial_empleados(self):
        """Dialog para ver y registrar pagos de empleados del día."""
        dialog = QDialog(self)
        dialog.setWindowTitle("👥 Pago de empleados")
        dialog.setMinimumWidth(480)
        dialog.setStyleSheet("background-color: #1a1a2e; color: white;")
        lay = QVBoxLayout(dialog)
        lay.setContentsMargins(20, 16, 20, 20)
        lay.setSpacing(10)

        titulo = QLabel("👥 Registrar pagos de empleados")
        titulo.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        titulo.setStyleSheet("color: white;")
        lay.addWidget(titulo)

        sub = QLabel("Los pagos se descontarán del efectivo al cerrar caja.")
        sub.setStyleSheet("color: #a0a0b0; font-size: 12px;")
        lay.addWidget(sub)

        filas_emp = []
        for i in range(5):
            row_e = QHBoxLayout()
            lbl_n = QLabel(f"Empleado {i+1}:")
            lbl_n.setStyleSheet("color: #a0a0b0; font-size: 12px;")
            lbl_n.setFixedWidth(90)
            in_nombre = QLineEdit()
            in_nombre.setPlaceholderText("Nombre")
            in_nombre.setFixedHeight(38)
            in_nombre.setStyleSheet("QLineEdit { background: #0f3460; border: 1px solid #e67e22; border-radius: 6px; padding: 8px; color: white; font-size: 13px; }")
            in_monto = QLineEdit()
            in_monto.setPlaceholderText("$0")
            in_monto.setFixedWidth(100)
            in_monto.setFixedHeight(38)
            in_monto.setStyleSheet("QLineEdit { background: #0f3460; border: 1px solid #e67e22; border-radius: 6px; padding: 8px; color: white; font-size: 13px; }")
            row_e.addWidget(lbl_n)
            row_e.addWidget(in_nombre)
            row_e.addWidget(in_monto)
            lay.addLayout(row_e)
            filas_emp.append((in_nombre, in_monto))

        lbl_total_emp = QLabel("Total a pagar: $0")
        lbl_total_emp.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        lbl_total_emp.setStyleSheet("color: #e67e22;")
        lay.addWidget(lbl_total_emp)

        # Guardar referencia para que cerrar_caja pueda leerla
        self._filas_empleados_dialog = filas_emp
        self._lbl_total_emp_dialog = lbl_total_emp

        def actualizar_total():
            total = 0
            for in_n, in_m in filas_emp:
                try:
                    if in_n.text().strip():
                        total += float(in_m.text().strip().replace(".", "").replace(",", ".") or 0)
                except ValueError:
                    pass
            lbl_total_emp.setText(f"Total a pagar: ${total:,.0f}")

        for in_n, in_m in filas_emp:
            in_m.textChanged.connect(lambda _: actualizar_total())
            in_n.textChanged.connect(lambda _: actualizar_total())

        btns = QHBoxLayout()
        btn_c = QPushButton("Cancelar")
        btn_c.setFixedHeight(40)
        btn_c.setStyleSheet("QPushButton { background: transparent; color: #a0a0b0; border: 1px solid #a0a0b0; border-radius: 8px; }")
        btn_c.clicked.connect(dialog.reject)
        btns.addWidget(btn_c)
        btn_ok = QPushButton("✅ Guardar pagos")
        btn_ok.setFixedHeight(40)
        btn_ok.setStyleSheet("QPushButton { background: #e67e22; color: white; border-radius: 8px; font-weight: bold; }")
        btn_ok.clicked.connect(dialog.accept)
        btns.addWidget(btn_ok)
        lay.addLayout(btns)

        if dialog.exec():
            # Guardar los pagos en la instancia para usarlos en cerrar_caja
            self._pagos_empleados_guardados = []
            for in_n, in_m in filas_emp:
                nombre = in_n.text().strip()
                if not nombre:
                    continue
                try:
                    monto = float(in_m.text().strip().replace(".", "").replace(",", ".") or 0)
                    if monto > 0:
                        self._pagos_empleados_guardados.append({"nombre": nombre, "monto": monto})
                except ValueError:
                    pass
            total = sum(p["monto"] for p in self._pagos_empleados_guardados)
            if self._pagos_empleados_guardados:
                QMessageBox.information(self, "✅", f"Pagos guardados: {_p(total)}\nSe descontarán al cerrar caja.")

    def ver_config_email(self):
        """Dialog de configuración de email."""
        dialog = QDialog(self)
        dialog.setWindowTitle("📧 Configuración de email")
        dialog.setMinimumWidth(480)
        dialog.setStyleSheet("background-color: #1a1a2e; color: white;")
        lay = QVBoxLayout(dialog)
        lay.setContentsMargins(20, 16, 20, 20)
        lay.setSpacing(10)

        titulo = QLabel("📧 Envío automático al cerrar caja")
        titulo.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        titulo.setStyleSheet("color: white;")
        lay.addWidget(titulo)

        cfg_mail = leer_email_config()

        chk_email = QCheckBox("Enviar resumen al cerrar caja")
        chk_email.setChecked(cfg_mail.get("habilitado", False))
        chk_email.setStyleSheet("color: white; font-size: 13px;")
        lay.addWidget(chk_email)

        def fila_input(label, valor, placeholder, echo=False):
            row = QHBoxLayout()
            lbl = QLabel(label)
            lbl.setStyleSheet("color: #a0a0b0; font-size: 12px;")
            lbl.setFixedWidth(140)
            inp = QLineEdit(valor)
            inp.setPlaceholderText(placeholder)
            inp.setFixedHeight(38)
            if echo:
                inp.setEchoMode(QLineEdit.EchoMode.Password)
            inp.setStyleSheet("QLineEdit { background: #0f3460; border: 1px solid #3498db; border-radius: 6px; padding: 8px; color: white; }")
            row.addWidget(lbl)
            row.addWidget(inp)
            lay.addLayout(row)
            return inp

        in_user = fila_input("Gmail remitente:", cfg_mail.get("smtp_user", ""), "tucuenta@gmail.com")
        in_pass = fila_input("Contraseña de app:", cfg_mail.get("smtp_pass", ""), "Contraseña de aplicación", echo=True)
        in_dest = fila_input("Destinatarios:", ", ".join(cfg_mail.get("destinatarios", ["milenamondaca17@gmail.com"])), "email1@gmail.com, email2@gmail.com")

        sub = QLabel("💡 La contraseña de app se genera en:\nmyaccount.google.com → Seguridad → Contraseñas de aplicación")
        sub.setStyleSheet("color: #606880; font-size: 11px;")
        lay.addWidget(sub)

        lbl_status = QLabel("")
        lbl_status.setStyleSheet("color: #27ae60; font-size: 12px;")
        lay.addWidget(lbl_status)

        btns = QHBoxLayout()
        btn_test = QPushButton("✉️ Probar envío")
        btn_test.setFixedHeight(38)
        btn_test.setStyleSheet("QPushButton { background: #0f3460; color: #3498db; border: 1px solid #3498db; border-radius: 8px; font-weight: bold; }")
        btns.addWidget(btn_test)
        btn_ok = QPushButton("💾 Guardar")
        btn_ok.setFixedHeight(38)
        btn_ok.setStyleSheet("QPushButton { background: #3498db; color: white; border-radius: 8px; font-weight: bold; }")
        btns.addWidget(btn_ok)
        lay.addLayout(btns)

        def guardar():
            cfg = {
                "smtp_user": in_user.text().strip(),
                "smtp_pass": in_pass.text().strip(),
                "destinatarios": [d.strip() for d in in_dest.text().split(",") if d.strip()],
                "habilitado": chk_email.isChecked()
            }
            guardar_email_config(cfg)
            lbl_status.setText("✅ Guardado correctamente")
            QTimer.singleShot(2000, lambda: lbl_status.setText(""))

        def probar():
            guardar()
            cfg = leer_email_config()
            if not cfg.get("smtp_user") or not cfg.get("smtp_pass"):
                lbl_status.setStyleSheet("color: #e74c3c; font-size: 12px;")
                lbl_status.setText("❌ Completá el Gmail remitente y la contraseña de app")
                return
            lbl_status.setStyleSheet("color: #f39c12; font-size: 12px;")
            lbl_status.setText("⏳ Enviando...")

            def _send():
                try:
                    destinatarios = cfg.get("destinatarios", ["milenamondaca17@gmail.com"])
                    for dest in destinatarios:
                        msg = MIMEMultipart()
                        msg["From"]    = cfg["smtp_user"]
                        msg["To"]      = dest
                        msg["Subject"] = "Juana Cash - Prueba de email"
                        msg.attach(MIMEText(
                            "Este es un email de prueba del sistema Juana Cash.\n\nSi lo recibiste, la configuracion esta correcta.",
                            "plain", "utf-8"
                        ))
                        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=10) as s:
                            s.login(cfg["smtp_user"], cfg["smtp_pass"])
                            s.send_message(msg)
                    QTimer.singleShot(0, lambda: (
                        lbl_status.setStyleSheet("color: #27ae60; font-size: 12px;"),
                        lbl_status.setText(f"✅ Enviado a {', '.join(destinatarios)}")
                    ))
                except Exception as e:
                    err = str(e)
                    QTimer.singleShot(0, lambda: (
                        lbl_status.setStyleSheet("color: #e74c3c; font-size: 12px;"),
                        lbl_status.setText(f"❌ Error: {err}")
                    ))

            threading.Thread(target=_send, daemon=True).start()

        btn_ok.clicked.connect(guardar)
        btn_test.clicked.connect(probar)
        dialog.exec()

    def _cargar_turno_activo(self):
        if self.turno_actual:
            return
        try:
            r = requests.get(f"{API_URL}/caja/turno-actual/{self.usuario_id}", timeout=5)
            if r.status_code == 200:
                data = r.json()
                if data.get("abierto"):
                    self.turno_actual = data
                    apertura = data.get("apertura", "")
                    monto_ap = float(data.get("monto_apertura", 0))

                    # Verificar si el turno es de un día anterior
                    turno_viejo = False
                    dias_abierto = 0
                    if apertura:
                        from datetime import date as _date, datetime as _datetime
                        try:
                            ap_date = _datetime.fromisoformat(apertura.replace(" ", "T")).date()
                            dias_abierto = (_date.today() - ap_date).days
                            turno_viejo = dias_abierto > 0
                        except Exception:
                            pass

                    if turno_viejo:
                        self.lbl_estado.setText("⚠️ Caja abierta (turno viejo)")
                        self.lbl_estado.setStyleSheet(f"color: {DANGER}; font-size: 15px; font-weight: bold;")
                        self._card_barra.setStyleSheet(f"background: {DANGER}; border-radius: 4px;")
                    else:
                        self.lbl_estado.setText("🟢 Caja abierta")
                        self.lbl_estado.setStyleSheet("color: #27ae60; font-size: 15px; font-weight: bold;")
                        self._card_barra.setStyleSheet("background: #27ae60; border-radius: 4px;")

                    self.lbl_apertura.setText(
                        f"Turno #{data['id']} — Monto inicial: {_p(monto_ap)}"
                        + (f" — Desde: {apertura[:16]}" if apertura else "")
                        + (f"  ⚠️ {dias_abierto} día(s) sin cerrar" if turno_viejo else "")
                    )
                    self.btn_abrir.setEnabled(False)
                    self.btn_cerrar.setEnabled(True)
                    self.btn_aporte.setEnabled(True)

                    if turno_viejo:
                        QTimer.singleShot(800, lambda: self._advertir_turno_viejo(data["id"], apertura[:16], dias_abierto))
        except Exception:
            pass

    def _advertir_turno_viejo(self, turno_id, apertura_str, dias):
        from PyQt6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout
        dlg = QDialog(self)
        dlg.setWindowTitle("Turno sin cerrar")
        dlg.setMinimumWidth(480)
        dlg.setStyleSheet(f"background: {BG_CARD}; color: {TEXT_MAIN};")
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(28, 28, 28, 24)
        lay.setSpacing(14)

        lbl_titulo = QLabel(f"Turno #{turno_id} sin cerrar")
        lbl_titulo.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
        lbl_titulo.setStyleSheet(f"color: {DANGER}; background: transparent;")
        lay.addWidget(lbl_titulo)

        lbl_msg = QLabel(
            f"Este turno lleva {dias} dia{'s' if dias > 1 else ''} abierto desde: {apertura_str}\n\n"
            f"Los totales de la pantalla incluyen ventas de todos esos dias.\n"
            f"Cerra el turno ahora para hacer la caja correcta del dia de hoy."
        )
        lbl_msg.setWordWrap(True)
        lbl_msg.setStyleSheet(f"color: {TEXT_MAIN}; font-size: 13px; background: transparent;")
        lay.addWidget(lbl_msg)

        btns = QHBoxLayout()
        btn_ignorar = QPushButton("Ignorar por ahora")
        btn_ignorar.setFixedHeight(40)
        btn_ignorar.setStyleSheet(f"QPushButton {{ background: transparent; color: {TEXT_MUTED}; border: 3px solid {BORDER}; border-radius: 8px; font-weight: bold; }}")
        btn_ignorar.clicked.connect(dlg.reject)
        btns.addWidget(btn_ignorar)

        btn_cerrar_turno = QPushButton(f"Cerrar turno #{turno_id} ahora")
        btn_cerrar_turno.setFixedHeight(40)
        btn_cerrar_turno.setStyleSheet(f"QPushButton {{ background: {DANGER}; color: white; border-radius: 8px; font-size: 13px; font-weight: bold; }} QPushButton:hover {{ background: #b91c1c; }}")
        btn_cerrar_turno.clicked.connect(dlg.accept)
        btns.addWidget(btn_cerrar_turno)
        lay.addLayout(btns)

        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.cerrar_caja()

    def showEvent(self, event):
        super().showEvent(event)
        self._cargar_turno_activo()
        self.cargar_historial()
        self.actualizar_ventas()
        self._timer_refresh.start()

    def hideEvent(self, event):
        super().hideEvent(event)
        self._timer_refresh.stop()

    def cargar_historial(self):
        from PyQt6.QtGui import QColor
        try:
            r = requests.get(f"{API_URL}/caja/historial", timeout=5)
            cierres = r.json() if r.status_code == 200 else []
        except Exception:
            cierres = []
        self.tabla_historial.setRowCount(0)
        self._cierres_data = cierres
        for c in cierres:
            row = self.tabla_historial.rowCount()
            self.tabla_historial.insertRow(row)
            total = float(c.get("monto_cierre_calculado", 0))
            diff  = float(c.get("diferencia", 0))
            col_diff = "#16a34a" if abs(diff) < 500 else "#dc2626"
            datos_col = [
                (c.get("cajero", ""),           "#e2e8f0"),
                (c.get("apertura", "")[-5:] if c.get("apertura") else "",  "#94a3b8"),
                (c.get("cierre", "")[-5:] if c.get("cierre") else "",      "#94a3b8"),
                (_p(c.get("efectivo", 0)),      "#16a34a"),
                (_p(c.get("debito", 0)),        "#10b981"),
                (_p(c.get("tarjeta", 0)),       "#3b82f6"),
                (_p(c.get("mercadopago_qr",0)), "#0284c7"),
                (_p(c.get("fiado", 0)),         "#dc2626"),
                (_p(total),                     "#f59e0b"),
            ]
            for col, (val, color) in enumerate(datos_col):
                item = QTableWidgetItem(str(val))
                item.setForeground(QColor(color))
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.tabla_historial.setItem(row, col, item)
            # Botón Ver detalle
            btn_ver = QPushButton("🔍")
            btn_ver.setFixedSize(44, 30)
            btn_ver.setFont(QFont("Segoe UI Emoji", 16))
            btn_ver.setToolTip("Ver resumen del cierre")
            btn_ver.setStyleSheet("QPushButton { background: #0f3460; color: white; border-radius: 6px; border: none; } QPushButton:hover { background: #1a4a8a; }")
            btn_ver.clicked.connect(lambda _, datos=c: self._ver_detalle_cierre(datos))
            self.tabla_historial.setCellWidget(row, 9, btn_ver)

    def _buscar_tickets_fecha(self):
        from PyQt6.QtGui import QColor
        fecha_str = self.date_picker.date().toString("yyyy-MM-dd")
        try:
            r = requests.get(f"{API_URL}/ventas/por-fecha?fecha={fecha_str}", timeout=5)
            ventas = r.json() if r.status_code == 200 else []
        except Exception:
            ventas = []
        nombres_metodo = {
            "efectivo": "Efectivo", "debito": "Débito", "tarjeta": "Tarjeta",
            "mercadopago_qr": "QR/MP", "transferencia": "Transfer.", "fiado": "Fiado",
        }
        self.tabla_tickets_fecha.setRowCount(0)
        total_dia = sum(float(v.get("total", 0)) for v in ventas if v.get("estado") != "anulada")
        cant = len([v for v in ventas if v.get("estado") != "anulada"])
        anuladas = len([v for v in ventas if v.get("estado") == "anulada"])
        resumen = f"{cant} tickets · Total: {_p(total_dia)}"
        if anuladas:
            resumen += f" · {anuladas} anulado(s)"
        self.lbl_resumen_fecha.setText(resumen)
        for v in ventas:
            row = self.tabla_tickets_fecha.rowCount()
            self.tabla_tickets_fecha.insertRow(row)
            self.tabla_tickets_fecha.setRowHeight(row, 26)
            item_num = QTableWidgetItem(f"#{v['numero']}")
            item_num.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tabla_tickets_fecha.setItem(row, 0, item_num)
            item_hora = QTableWidgetItem(v.get("hora", ""))
            item_hora.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tabla_tickets_fecha.setItem(row, 1, item_hora)
            self.tabla_tickets_fecha.setItem(row, 2, QTableWidgetItem(v.get("cajero", "")))
            total = float(v.get("total", 0))
            item_total = QTableWidgetItem(_p(total))
            item_total.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.tabla_tickets_fecha.setItem(row, 3, item_total)
            metodo_raw = v.get("metodo", "")
            self.tabla_tickets_fecha.setItem(row, 4, QTableWidgetItem(
                nombres_metodo.get(metodo_raw, metodo_raw.capitalize())
            ))
            estado = v.get("estado", "")
            item_estado = QTableWidgetItem(estado.capitalize())
            if estado == "anulada":
                item_estado.setForeground(QColor("#ef4444"))
            self.tabla_tickets_fecha.setItem(row, 5, item_estado)

    def _ver_detalle_cierre(self, c):
        from PyQt6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout
        dlg = QDialog(self)
        dlg.setWindowTitle(f"Resumen cierre — {c.get('cajero','')} {c.get('apertura','')[:10]}")
        dlg.setMinimumWidth(420)
        dlg.setStyleSheet(f"background: {BG_CARD}; color: {TEXT_MAIN};")
        lay = QVBoxLayout(dlg)
        lay.setSpacing(8)
        lay.setContentsMargins(24, 20, 24, 20)

        def titulo(txt):
            l = QLabel(txt)
            l.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
            l.setStyleSheet(f"color: {TEXT_MAIN}; background: transparent; margin-top: 6px;")
            lay.addWidget(l)

        def fila(lbl, val, color="#e2e8f0"):
            r = QHBoxLayout()
            l1 = QLabel(lbl); l1.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 13px; background: transparent;")
            l2 = QLabel(val); l2.setStyleSheet(f"color: {color}; font-size: 14px; font-weight: bold; background: transparent;")
            r.addWidget(l1); r.addStretch(); r.addWidget(l2)
            lay.addLayout(r)

        titulo(f"👤 {c.get('cajero','')}  |  {c.get('apertura','')} → {c.get('cierre','')}")

        sep = QFrame(); sep.setFixedHeight(1); sep.setStyleSheet(f"background:{BORDER}; border:none;")
        lay.addWidget(sep)

        titulo("Cobros del turno")
        fila("💵 Efectivo",          _p(c.get("efectivo", 0)),       "#16a34a")
        fila("🏧 Débito",            _p(c.get("debito", 0)),         "#10b981")
        fila("💳 Tarjeta",           _p(c.get("tarjeta", 0)),        "#3b82f6")
        fila("📱 QR / Mercado Pago", _p(c.get("mercadopago_qr", 0)),"#0284c7")
        fila("🏦 Transferencia",     _p(c.get("transferencia", 0)),  "#7c3aed")
        fila("💸 Fiado",             _p(c.get("fiado", 0)),          "#dc2626")

        total = float(c.get("monto_cierre_calculado", 0))
        sep2 = QFrame(); sep2.setFixedHeight(1); sep2.setStyleSheet(f"background:{BORDER}; border:none;")
        lay.addWidget(sep2)
        fila("💰 Total vendido",     _p(total),                      "#f59e0b")

        carn  = float(c.get("carniceria", 0))
        fiam  = float(c.get("fiambreria", 0))
        merc  = float(c.get("mercaderia", 0))
        if carn + fiam + merc > 0:
            from PyQt6.QtWidgets import QProgressBar
            sep3 = QFrame(); sep3.setFixedHeight(1); sep3.setStyleSheet(f"background:{BORDER}; border:none;")
            lay.addWidget(sep3)
            titulo("Venta por departamento")
            total_dept = carn + fiam + merc

            def barra_dept(icono, nombre, monto, color):
                row_d = QHBoxLayout(); row_d.setSpacing(8)
                lbl_n = QLabel(f"{icono} {nombre}")
                lbl_n.setFixedWidth(110)
                lbl_n.setStyleSheet(f"color:{TEXT_MUTED}; font-size:12px; background:transparent;")
                row_d.addWidget(lbl_n)
                bar = QProgressBar()
                bar.setRange(0, 1000)
                bar.setValue(int(1000 * monto / total_dept) if total_dept > 0 else 0)
                bar.setFixedHeight(14)
                bar.setTextVisible(False)
                bar.setStyleSheet(
                    f"QProgressBar {{ background:{BORDER}; border-radius:7px; border:none; }}"
                    f"QProgressBar::chunk {{ background:{color}; border-radius:7px; }}"
                )
                row_d.addWidget(bar, 1)
                pct = int(100 * monto / total_dept) if total_dept > 0 else 0
                lbl_v = QLabel(f"{_p(monto)}  {pct}%")
                lbl_v.setFixedWidth(120)
                lbl_v.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                lbl_v.setStyleSheet(f"color:{color}; font-size:12px; font-weight:bold; background:transparent;")
                row_d.addWidget(lbl_v)
                lay.addLayout(row_d)

            barra_dept("🛒", "Mercadería", merc, "#3b82f6")
            barra_dept("🥩", "Carnicería", carn, "#ef4444")
            barra_dept("🍖", "Fiambrería", fiam, "#f59e0b")

        titulo("Caja")
        fila("Monto inicial",        _p(c.get("monto_apertura", 0)), "#94a3b8")
        if c.get("total_aportes", 0):
            fila("Aportes",          _p(c.get("total_aportes", 0)),  "#b45309")
        fila("Gastos del turno",     f"-{_p(c.get('total_gastos',0))}", "#e74c3c")
        fila("Declarado por cajero", _p(c.get("monto_cierre_declarado", 0)), "#e2e8f0")
        diff = float(c.get("diferencia", 0))
        fila("Diferencia",
             ("+" if diff >= 0 else "") + _p(diff),
             "#16a34a" if abs(diff) < 500 else "#dc2626")

        btns_row = QHBoxLayout()
        btn_ventas = QPushButton("🧾 Ver ventas del turno")
        btn_ventas.setFixedHeight(40)
        btn_ventas.setStyleSheet(f"QPushButton {{ background: {PRIMARY}; color: white; border-radius: 8px; font-size: 13px; font-weight: bold; padding: 0 14px; }}")
        btn_ventas.clicked.connect(lambda: self._ver_ventas_turno(c, dlg))
        btns_row.addWidget(btn_ventas)

        btn_c = QPushButton("Cerrar")
        btn_c.setFixedHeight(40)
        btn_c.setStyleSheet(f"QPushButton {{ background: {BG_MAIN}; color: {TEXT_MUTED}; border: 3px solid {BORDER}; border-radius: 8px; font-weight: bold; }}")
        btn_c.clicked.connect(dlg.accept)
        btns_row.addWidget(btn_c)
        lay.addLayout(btns_row)
        dlg.exec()

    def _ver_ventas_turno(self, cierre, parent=None):
        from PyQt6.QtWidgets import QDialog, QVBoxLayout
        ventana = parent or self

        apertura = cierre.get("apertura", "")
        cierre_dt = cierre.get("cierre", "")
        cajero = cierre.get("cajero", "")

        try:
            params = {}
            if apertura:
                params["desde"] = apertura.replace(" ", "T")
            if cierre_dt:
                params["hasta"] = cierre_dt.replace(" ", "T")
            r = requests.get(f"{API_URL}/reportes/hoy", params=params, timeout=5)
            ventas = r.json().get("ventas", []) if r.status_code == 200 else []
        except Exception as e:
            QMessageBox.critical(ventana, "Error", str(e))
            return

        dlg = QDialog(ventana)
        dlg.setWindowTitle(f"🧾 Ventas — {cajero}  {apertura[:10] if apertura else ''}")
        dlg.setMinimumWidth(560)
        dlg.setMinimumHeight(480)
        dlg.setStyleSheet(f"background: {BG_CARD}; color: {TEXT_MAIN};")
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(8)

        titulo = QLabel(f"🧾 {len(ventas)} ventas — {cajero}  {apertura[:16] if apertura else ''}")
        titulo.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
        titulo.setStyleSheet(f"color: {TEXT_MAIN}; background: transparent;")
        lay.addWidget(titulo)

        if not ventas:
            lay.addWidget(QLabel("Sin ventas registradas para este turno."))
        else:
            tabla_v = QTableWidget()
            tabla_v.setColumnCount(6)
            tabla_v.setHorizontalHeaderLabels(["#", "Total", "Método", "Estado", "Hora", "📱"])
            tabla_v.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
            tabla_v.setColumnWidth(0, 60)
            tabla_v.setColumnWidth(2, 100)
            tabla_v.setColumnWidth(3, 80)
            tabla_v.setColumnWidth(4, 60)
            tabla_v.setColumnWidth(5, 44)
            tabla_v.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            tabla_v.setAlternatingRowColors(True)
            tabla_v.setStyleSheet(f"QTableWidget {{ background: {BG_MAIN}; border: 3px solid {BORDER}; border-radius: 6px; gridline-color: {BORDER}; }} QHeaderView::section {{ background: {BG_CARD}; color: {TEXT_MUTED}; padding: 4px; border: none; }}")
            tabla_v.setRowCount(len(ventas))

            nombres_m = {
                "efectivo": "💵 Efectivo", "debito": "🏧 Débito",
                "tarjeta": "💳 Tarjeta", "mercadopago_qr": "📱 QR/MP",
                "transferencia": "🏦 Transf.", "fiado": "💸 Fiado",
            }
            for i, v in enumerate(ventas):
                tabla_v.setItem(i, 0, QTableWidgetItem(str(v["numero"])))
                tabla_v.setItem(i, 1, QTableWidgetItem(_p(v["total"])))
                tabla_v.setItem(i, 2, QTableWidgetItem(nombres_m.get(v.get("metodo_pago", ""), v.get("metodo_pago", ""))))
                estado = v.get("estado", "completada")
                item_e = QTableWidgetItem("✅" if estado == "completada" else "🚫")
                item_e.setForeground(Qt.GlobalColor.green if estado == "completada" else Qt.GlobalColor.red)
                tabla_v.setItem(i, 3, item_e)
                tabla_v.setItem(i, 4, QTableWidgetItem(v.get("fecha", "")[-8:-3] if v.get("fecha") else ""))

                btn_wa = QPushButton("📱")
                btn_wa.setFixedSize(38, 26)
                btn_wa.setToolTip("Reenviar por WhatsApp")
                btn_wa.setStyleSheet("QPushButton { background: #25D366; color: white; border-radius: 4px; font-size: 12px; }")
                btn_wa.clicked.connect(lambda _, vid=v["id"], num=v["numero"]: self.reenviar_whatsapp_ticket(vid, num, dlg))
                tabla_v.setCellWidget(i, 5, btn_wa)

            lay.addWidget(tabla_v)

        btn_cerrar = QPushButton("Cerrar")
        btn_cerrar.setFixedHeight(38)
        btn_cerrar.setStyleSheet(f"QPushButton {{ background: {BG_MAIN}; color: {TEXT_MUTED}; border: 3px solid {BORDER}; border-radius: 8px; font-weight: bold; }}")
        btn_cerrar.clicked.connect(dlg.accept)
        lay.addWidget(btn_cerrar)
        dlg.exec()

    def abrir_caja(self):
        try:
            monto = float(self.input_monto.text().strip().replace(".", "").replace(",", ".") or 0)
        except ValueError:
            QMessageBox.warning(self, "Error", "Ingresá un monto válido")
            return
        try:
            r = requests.post(f"{API_URL}/caja/abrir", json={"usuario_id": self.usuario_id, "monto_apertura": monto}, timeout=5)
            if r.status_code == 200:
                # Reload full turno data so apertura datetime and monto_apertura are correct
                self.turno_actual = None
                self._cargar_turno_activo()
                self.lbl_estado.setText("🟢 Caja abierta")
                self.lbl_estado.setStyleSheet("color: #27ae60; font-size: 15px; font-weight: bold;")
                self._card_barra.setStyleSheet("background: #27ae60; border-radius: 4px;")
                self.btn_abrir.setEnabled(False)
                self.btn_cerrar.setEnabled(True)
                self.btn_aporte.setEnabled(True)
                try:
                    requests.post(f"{API_URL}/sesiones/registrar", json={"usuario_id": self.usuario_id, "nombre_cajero": self.nombre_cajero, "accion": "APERTURA_CAJA", "detalle": f"Monto inicial: ${monto:.2f}"}, timeout=3)
                except Exception:
                    pass
            else:
                QMessageBox.warning(self, "Error", "No se pudo abrir la caja")
        except Exception:
            QMessageBox.critical(self, "Error", "No se puede conectar al servidor")

    def cerrar_caja(self):
        if not self.turno_actual:
            return

        apertura = self._apertura_iso()
        params_turno = {"desde": apertura} if apertura else {}

        datos_ok = True
        try:
            r_hoy = requests.get(f"{API_URL}/reportes/hoy", params=params_turno, timeout=5)
            if r_hoy.status_code == 200:
                datos_hoy = r_hoy.json()
            else:
                datos_hoy = {}; datos_ok = False
        except Exception:
            datos_hoy = {}; datos_ok = False

        try:
            r_gastos = requests.get(f"{API_URL}/gastos/hoy", params=params_turno, timeout=5)
            if r_gastos.status_code == 200:
                datos_gastos = r_gastos.json()
            else:
                datos_gastos = {}; datos_ok = False
        except Exception:
            datos_gastos = {}; datos_ok = False

        if not datos_ok:
            QMessageBox.critical(
                self, "Error al cerrar turno",
                "❌ No se pudieron cargar los datos del turno.\n\n"
                "Verificá que el sistema esté funcionando e intentá de nuevo.\n"
                "No se puede cerrar con datos incompletos."
            )
            return

        ventas = datos_hoy.get("ventas", [])
        desglose = datos_hoy.get("desglose_metodos", {})
        totales = {
            "efectivo":       float(desglose.get("efectivo", 0)),
            "debito":         float(desglose.get("debito", 0)),
            "tarjeta":        float(desglose.get("tarjeta", 0)),
            "mercadopago_qr": float(desglose.get("mercadopago_qr", 0)),
            "transferencia":  float(desglose.get("transferencia", 0)),
            "fiado":          float(desglose.get("fiado", 0)),
        }
        cant_tickets = 0
        cant_celular = 0
        for v in ventas:
            if v.get("estado") == "completada":
                cant_tickets += 1
                if v.get("origen", "") in ("celular", "celular_offline"):
                    cant_celular += 1

        total_vendido = datos_hoy.get("total_vendido", 0)
        total_gastos  = datos_gastos.get("total", 0)
        ticket_prom   = (total_vendido / cant_tickets) if cant_tickets > 0 else 0

        try:
            monto_apertura = float(self.turno_actual.get("monto_apertura", 0))
        except Exception:
            monto_apertura = 0

        total_aportes = 0.0
        aportes_lista = []
        try:
            r_ap = requests.get(f"{API_URL}/caja/aportes/{self.turno_actual['id']}", timeout=3)
            if r_ap.status_code == 200:
                ap_data = r_ap.json()
                total_aportes = float(ap_data.get("total_efectivo", ap_data.get("total", 0)))
                aportes_lista = ap_data.get("aportes", [])
        except Exception:
            pass

        cobros_fiado = []
        total_cobros_fiado_ef = 0.0
        fiados_nuevos_turno = []
        from datetime import datetime as _dtnow
        _hasta = _dtnow.now().strftime("%Y-%m-%dT%H:%M:%S")
        _desde = apertura or ""
        if _desde:
            try:
                r_cf = requests.get(f"{API_URL}/fiados/cobros-turno",
                                    params={"desde": _desde, "hasta": _hasta}, timeout=10)
                if r_cf.status_code == 200:
                    cf_data = r_cf.json()
                    cobros_fiado = cf_data.get("cobros", [])
                    total_cobros_fiado_ef = float(cf_data.get("total_efectivo", 0))
                else:
                    datos_ok = False
            except Exception:
                datos_ok = False
            try:
                r_fn = requests.get(f"{API_URL}/fiados/turno",
                                    params={"desde": _desde, "hasta": _hasta}, timeout=10)
                if r_fn.status_code == 200:
                    fiados_nuevos_turno = r_fn.json()
            except Exception:
                pass

        if not datos_ok:
            QMessageBox.critical(
                self, "Error al cerrar turno",
                "❌ No se pudieron cargar los datos del turno.\n\n"
                "Verificá que el sistema esté funcionando e intentá de nuevo.\n"
                "No se puede cerrar con datos incompletos."
            )
            return

        efectivo_esperado = (total_vendido
            + monto_apertura
            + total_aportes
            + total_cobros_fiado_ef
            - totales["debito"]
            - totales["tarjeta"]
            - totales["mercadopago_qr"]
            - totales["transferencia"]
            - totales["fiado"]
            - total_gastos)

        # Departamentos del turno (producto 930=Carnicería, 1003=Fiambrería)
        try:
            from datetime import datetime as _dt_cat
            _dep_params = {}
            if apertura:
                _dep_params["desde"] = apertura
            _dep_params["hasta"] = _dt_cat.now().strftime("%Y-%m-%dT%H:%M:%S")
            r_dep = requests.get(f"{API_URL}/reportes/departamentos", params=_dep_params, timeout=5)
            deptos = r_dep.json() if r_dep.status_code == 200 else {}
        except Exception:
            deptos = {}
        total_carne = deptos.get("carniceria", 0)
        total_fiamb = deptos.get("fiambreria", 0)

        dialog = QDialog(self)
        dialog.setWindowTitle("Cierre de caja")
        dialog.setMinimumWidth(520)
        dialog.setStyleSheet("background-color: #1a1a2e; color: white;")
        from PyQt6.QtWidgets import QApplication as _QApp
        _scr = _QApp.primaryScreen()
        if _scr:
            _avail = _scr.availableGeometry()
            dialog.resize(560, min(int(_avail.height() * 0.88), 780))
        from PyQt6.QtWidgets import QScrollArea
        outer_lay = QVBoxLayout(dialog)
        outer_lay.setContentsMargins(0, 0, 0, 0)
        outer_lay.setSpacing(0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: #1a1a2e; } QScrollBar:vertical { width: 8px; background: #0f3460; } QScrollBar::handle:vertical { background: #3498db; border-radius: 4px; }")
        _contenedor = QWidget()
        _contenedor.setStyleSheet("background: #1a1a2e;")
        scroll.setWidget(_contenedor)
        outer_lay.addWidget(scroll, 1)
        lay = QVBoxLayout(_contenedor)
        lay.setContentsMargins(24, 20, 24, 10)
        lay.setSpacing(10)

        titulo = QLabel("RESUMEN DE CIERRE")
        titulo.setFont(QFont("Arial", 16, QFont.Weight.Bold))
        titulo.setStyleSheet("color: white;")
        titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(titulo)

        stats_frame = QFrame()
        stats_frame.setStyleSheet("QFrame { background: #0f3460; border-radius: 8px; }")
        stats_lay = QHBoxLayout(stats_frame)
        stats_lay.setContentsMargins(14, 10, 14, 10)
        stats_lay.setSpacing(0)
        for s_txt, s_val, s_color in [
            ("Tickets", str(cant_tickets), "#3498db"),
            ("📱 Celular", str(cant_celular), "#9b59b6"),
            ("Promedio", _p(ticket_prom), "#27ae60"),
            ("Apertura", str(self.turno_actual.get("apertura","?"))[:16].replace("T"," "), "#f39c12"),
        ]:
            col = QVBoxLayout()
            l1 = QLabel(s_txt); l1.setStyleSheet("color: #a0a0b0; font-size: 11px;"); l1.setAlignment(Qt.AlignmentFlag.AlignCenter)
            l2 = QLabel(s_val); l2.setStyleSheet(f"color: {s_color}; font-size: 15px; font-weight: bold;"); l2.setAlignment(Qt.AlignmentFlag.AlignCenter)
            col.addWidget(l1); col.addWidget(l2)
            stats_lay.addLayout(col)
        lay.addWidget(stats_frame)

        sep = QFrame(); sep.setFixedHeight(1); sep.setStyleSheet("background: #0f3460; border: none;")
        lay.addWidget(sep)

        subtitulo = QLabel("DEBES TENER EN CAJA:")
        subtitulo.setStyleSheet("color: #a0a0b0; font-size: 12px; letter-spacing: 2px; font-weight: bold;")
        lay.addWidget(subtitulo)

        def fila_metodo(icono, nombre, monto, color, detalle=""):
            f = QFrame()
            f.setStyleSheet(f"QFrame {{ background: #16213e; border-radius: 8px; border-left: 3px solid {color}; }}")
            fl = QHBoxLayout(f)
            fl.setContentsMargins(14, 10, 14, 10)
            lbl_n = QLabel(f"{icono}  {nombre}")
            lbl_n.setStyleSheet(f"color: {color}; font-size: 14px; font-weight: bold;")
            fl.addWidget(lbl_n)
            if detalle:
                lbl_d = QLabel(detalle); lbl_d.setStyleSheet("color: #606880; font-size: 11px;")
                fl.addWidget(lbl_d)
            fl.addStretch()
            lbl_m = QLabel(_p(monto))
            lbl_m.setFont(QFont("Arial", 16, QFont.Weight.Bold))
            lbl_m.setStyleSheet(f"color: {color};")
            fl.addWidget(lbl_m)
            lay.addWidget(f)
            return lbl_m

        detalle_ef = (f"total {_p(total_vendido)} + inicio {_p(monto_apertura)}"
            + (f" + aporte {_p(total_aportes)}" if total_aportes else "")
            + (f" + cobros fiado ef. {_p(total_cobros_fiado_ef)}" if total_cobros_fiado_ef else "")
            + f" - no efectivo {_p(totales['debito'] + totales['tarjeta'] + totales['mercadopago_qr'] + totales['transferencia'] + totales['fiado'])}"
            + f" - gastos {_p(total_gastos)}")
        lbl_ef_card = fila_metodo("💵", "Efectivo",          efectivo_esperado,         "#27ae60", detalle_ef)
        fila_metodo("🏧", "Débito",            totales["debito"],         "#10b981")
        fila_metodo("💳", "Tarjeta",           totales["tarjeta"],        "#3498db")
        fila_metodo("📱", "Mercado Pago/QR",   totales["mercadopago_qr"], "#009ee3")
        fila_metodo("🏦", "Transferencia",     totales["transferencia"],  "#9b59b6")
        fila_metodo("💸", "Fiado (pendiente)", totales["fiado"],          "#e74c3c")

        if cobros_fiado:
            sep_cf = QFrame(); sep_cf.setFixedHeight(1); sep_cf.setStyleSheet("background: #0f3460; border: none;")
            lay.addWidget(sep_cf)
            lbl_cf_titulo = QLabel("💳 COBROS DE FIADO DEL TURNO")
            lbl_cf_titulo.setStyleSheet("color: #f39c12; font-size: 12px; letter-spacing: 1px; font-weight: bold;")
            lay.addWidget(lbl_cf_titulo)
            _em_fiado = {"efectivo": "💵", "transferencia": "🏦", "mercadopago_qr": "📱",
                         "debito": "🏧", "tarjeta": "💳"}
            _cf_ef_total = 0.0
            _cf_otros_total = 0.0
            for cf in cobros_fiado:
                _met = cf.get("metodo", "efectivo")
                _em = _em_fiado.get(_met, "💰")
                _canc = " ✅DEUDA CANCELADA" if cf.get("cancelado") else ""
                if _met == "efectivo":
                    _cf_ef_total += cf.get("monto", 0)
                    _nota = " → cajón"
                    _col = "#27ae60"
                else:
                    _cf_otros_total += cf.get("monto", 0)
                    _nota = " → banco"
                    _col = "#9b59b6"
                fila_metodo(_em, f"{cf.get('cliente','?')}{_canc}{_nota}", cf.get("monto", 0), _col)
            if _cf_ef_total > 0:
                fila_metodo("✅", f"  Subtotal efectivo fiado (suma al cajón)", _cf_ef_total, "#27ae60")
            if _cf_otros_total > 0:
                fila_metodo("🏦", f"  Subtotal otros medios (verificar banco)", _cf_otros_total, "#9b59b6")

        sep2 = QFrame(); sep2.setFixedHeight(1); sep2.setStyleSheet("background: #0f3460; border: none;")
        lay.addWidget(sep2)

        resumen_frame = QFrame()
        resumen_frame.setStyleSheet("QFrame { background: #0f3460; border-radius: 8px; }")
        res_lay = QVBoxLayout(resumen_frame)
        res_lay.setContentsMargins(14, 10, 14, 10); res_lay.setSpacing(4)
        for txt, val, color in [
            ("Total vendido:",    _p(total_vendido),                            "#27ae60"),
            ("Fiado del turno:",  _p(totales['fiado']),                         "#e74c3c"),
            ("Gastos del turno:", f"-{_p(total_gastos)}",                       "#e74c3c"),
            ("Neto del turno:",   _p(total_vendido - total_gastos),             "#f39c12"),
        ]:
            rw = QHBoxLayout()
            l1 = QLabel(txt); l1.setStyleSheet("color: #a0a0b0; font-size: 13px;")
            l2 = QLabel(val); l2.setStyleSheet(f"color: {color}; font-size: 14px; font-weight: bold;")
            rw.addWidget(l1); rw.addStretch(); rw.addWidget(l2)
            res_lay.addLayout(rw)
        lay.addWidget(resumen_frame)

        # ── PAGO DE EMPLEADOS ─────────────────────────────────────────────
        sep_emp = QFrame(); sep_emp.setFixedHeight(1)
        sep_emp.setStyleSheet("background: #0f3460; border: none;")
        lay.addWidget(sep_emp)

        lbl_emp = QLabel("👥 Pago de empleados (opcional)")
        lbl_emp.setStyleSheet("color: #a0a0b0; font-size: 13px; font-weight: bold;")
        lay.addWidget(lbl_emp)

        emp_frame = QFrame()
        emp_frame.setStyleSheet("QFrame { background: #0f3460; border-radius: 8px; }")
        emp_lay = QVBoxLayout(emp_frame)
        emp_lay.setContentsMargins(12, 10, 12, 10)
        emp_lay.setSpacing(6)

        # Hasta 5 filas de empleados: nombre + monto
        filas_emp = []
        for i in range(5):
            row_e = QHBoxLayout()
            lbl_n = QLabel(f"Empleado {i+1}:")
            lbl_n.setStyleSheet("color: #a0a0b0; font-size: 12px;")
            lbl_n.setFixedWidth(90)
            in_nombre = QLineEdit()
            in_nombre.setPlaceholderText("Nombre")
            in_nombre.setFixedHeight(34)
            in_nombre.setStyleSheet("QLineEdit { background: #16213e; border: 1px solid #9b59b6; border-radius: 6px; padding: 6px; color: white; font-size: 12px; }")
            in_monto = QLineEdit()
            in_monto.setPlaceholderText("$0")
            in_monto.setFixedWidth(90)
            in_monto.setFixedHeight(34)
            in_monto.setStyleSheet("QLineEdit { background: #16213e; border: 1px solid #9b59b6; border-radius: 6px; padding: 6px; color: white; font-size: 12px; }")
            row_e.addWidget(lbl_n)
            row_e.addWidget(in_nombre)
            row_e.addWidget(in_monto)
            emp_lay.addLayout(row_e)
            filas_emp.append((in_nombre, in_monto))

        lbl_total_emp = QLabel("Total empleados: $0")
        lbl_total_emp.setStyleSheet("color: #9b59b6; font-size: 13px; font-weight: bold;")
        emp_lay.addWidget(lbl_total_emp)
        lay.addWidget(emp_frame)

        def actualizar_total_emp():
            total = 0
            for in_n, in_m in filas_emp:
                try:
                    if in_n.text().strip() and in_m.text().strip():
                        total += float(in_m.text().strip().replace(".", "").replace(",", ".") or 0)
                except ValueError:
                    pass
            lbl_total_emp.setText(f"Total empleados: {_p(total)}")
            ef_neto = efectivo_esperado - total
            input_declarado.setPlaceholderText(_p(ef_neto).lstrip("$"))
            lbl_ef_card.setText(_p(ef_neto))

        for in_n, in_m in filas_emp:
            in_m.textChanged.connect(lambda _: actualizar_total_emp())

        # "Efectivo contado" va FUERA del scroll para que siempre sea visible
        # independientemente del tamaño de pantalla. Se agrega a outer_lay más abajo.
        _decl_frame = QFrame()
        _decl_frame.setStyleSheet("QFrame { background: #1a1a2e; border-top: 1px solid #0f3460; }")
        row_decl = QHBoxLayout(_decl_frame)
        row_decl.setContentsMargins(24, 10, 24, 4)
        lbl_d = QLabel("Efectivo contado ($):")
        lbl_d.setStyleSheet("color: #a0a0b0; font-size: 13px; background: transparent;")
        row_decl.addWidget(lbl_d)
        input_declarado = QLineEdit()
        input_declarado.setPlaceholderText(_p(efectivo_esperado).lstrip("$"))
        input_declarado.setFixedWidth(160); input_declarado.setFixedHeight(42)
        input_declarado.setStyleSheet("QLineEdit { background: #0f3460; border: 2px solid #e94560; border-radius: 8px; padding: 8px; color: white; font-size: 16px; font-weight: bold; }")
        row_decl.addWidget(input_declarado)

        # Pre-cargar empleados guardados en los campos del diálogo
        for i, pago in enumerate((self._pagos_empleados_guardados or [])[:5]):
            filas_emp[i][0].setText(pago["nombre"])
            filas_emp[i][1].setText(str(int(pago["monto"])))
        actualizar_total_emp()

        outer_lay.addWidget(_decl_frame)

        btns = QHBoxLayout()
        btns.setContentsMargins(24, 8, 24, 16)
        btn_c = QPushButton("Cancelar"); btn_c.setFixedHeight(42)
        btn_c.setStyleSheet("QPushButton { background: transparent; color: #a0a0b0; border: 1px solid #a0a0b0; border-radius: 8px; }")
        btn_c.clicked.connect(dialog.reject); btns.addWidget(btn_c)

        btn_exp = QPushButton("Exportar .txt"); btn_exp.setFixedHeight(42)
        btn_exp.setStyleSheet("QPushButton { background: #0f3460; color: #3498db; border-radius: 8px; font-size: 13px; font-weight: bold; border: 1px solid #3498db; }")
        btns.addWidget(btn_exp)

        btn_ok = QPushButton("Confirmar cierre"); btn_ok.setFixedHeight(42)
        btn_ok.setStyleSheet("QPushButton { background: #27ae60; color: white; border-radius: 8px; font-size: 14px; font-weight: bold; }")
        btns.addWidget(btn_ok)
        outer_lay.addLayout(btns)

        def _obtener_pagos_empleados():
            pagos = []
            for in_n, in_m in filas_emp:
                nombre = in_n.text().strip()
                if not nombre:
                    continue
                try:
                    monto = float(in_m.text().strip().replace(".", "").replace(",", ".") or 0)
                    if monto > 0:
                        pagos.append({"nombre": nombre, "monto": monto})
                except ValueError:
                    pass
            return pagos

        def _txt_cierre(decl=None, diff=None):
            from datetime import datetime
            ts = datetime.now().strftime("%Y-%m-%d %H:%M")
            pagos_emp = _obtener_pagos_empleados()
            total_emp = sum(p["monto"] for p in pagos_emp)
            ls = ["="*40, "   JUANA CASH - CIERRE DE CAJA", "="*40,
                  f"Fecha:       {ts}", f"Cajero:      {getattr(self,'nombre_cajero','?')}",
                  f"Tickets:     {cant_tickets}", f"Prom ticket: ${ticket_prom:,.2f}",
                  "-"*40,
                  f"CAJA INICIAL:  ${monto_apertura:,.2f}",
                  "-"*40,
                  f"Efectivo:    ${totales['efectivo']:,.2f}",
                  f"Debito:      ${totales['debito']:,.2f}",
                  f"Tarjeta:     ${totales['tarjeta']:,.2f}",
                  f"Mdo Pago:    ${totales['mercadopago_qr']:,.2f}",
                  f"Transfer.:   ${totales['transferencia']:,.2f}",
                  f"Fiado:       ${totales['fiado']:,.2f}",
                  "-"*40,
                  f"Total:       ${total_vendido:,.2f}"]
            # Gastos con detalle
            lista_gastos = datos_gastos.get("gastos", [])
            if lista_gastos:
                ls.append("GASTOS DEL TURNO:")
                for g in lista_gastos:
                    ls.append(f"  {g['descripcion']:22s} -${float(g['monto']):,.2f}")
                ls.append(f"  {'Total gastos:':22s} -${total_gastos:,.2f}")
            else:
                ls.append(f"Gastos:     -${total_gastos:,.2f}")
            ls += [f"NETO:        ${total_vendido - total_gastos:,.2f}",
                   "-"*40,
                   "POR DEPARTAMENTO:",
                   f"  {'Carniceria:':22s} ${total_carne:,.2f}",
                   f"  {'Fiambreria:':22s} ${total_fiamb:,.2f}",
                   "-"*40,
                   f"Ef. esperad: ${efectivo_esperado:,.2f}"]
            # Cobros de fiado
            if cobros_fiado:
                ls.append("-"*40)
                ls.append("COBROS DE FIADO:")
                _txt_ef = 0.0
                _txt_ot = 0.0
                for _cf in cobros_fiado:
                    _met = _cf.get("metodo", "efectivo")
                    _canc = " [CANCELA DEUDA]" if _cf.get("cancelado") else ""
                    _dest = "cajón" if _met == "efectivo" else "banco"
                    ls.append(f"  {_cf.get('cliente','?'):20s} ${_cf.get('monto',0):,.2f}  {_met}/{_dest}{_canc}")
                    if _met == "efectivo":
                        _txt_ef += _cf.get("monto", 0)
                    else:
                        _txt_ot += _cf.get("monto", 0)
                if _txt_ef > 0:
                    ls.append(f"  {'Subtotal cajón:':20s} ${_txt_ef:,.2f}")
                if _txt_ot > 0:
                    ls.append(f"  {'Subtotal banco:':20s} ${_txt_ot:,.2f} (verificar)")
            if decl is not None:
                ls += ["-"*40, f"Ef. contado: ${decl:,.2f}", f"Diferencia:  ${diff:+,.2f}"]
            if pagos_emp:
                ls += ["-"*40, "PAGOS DE EMPLEADOS:"]
                for p in pagos_emp:
                    ls.append(f"  {p['nombre']:20s} ${p['monto']:,.2f}")
                ls.append(f"  Total empleados:     ${total_emp:,.2f}")
                ls.append(f"  Efectivo neto:       ${(efectivo_esperado if decl is None else decl) - total_emp:,.2f}")
            ls += ["="*40]
            return "\n".join(ls)


        def exportar():
            import os; from datetime import datetime
            ruta = os.path.join(os.path.expanduser("~"), "JuanaCash_Tickets",
                                f"cierre_{datetime.now().strftime('%Y%m%d_%H%M')}.txt")
            os.makedirs(os.path.dirname(ruta), exist_ok=True)
            with open(ruta, "w", encoding="utf-8") as fh: fh.write(_txt_cierre())
            QMessageBox.information(dialog, "Exportado", f"Guardado en:\n{ruta}")

        btn_exp.clicked.connect(exportar)

        def confirmar_cierre():
            pagos_dialog = _obtener_pagos_empleados()
            total_emp_dialog = sum(p["monto"] for p in pagos_dialog)
            net_esperado = efectivo_esperado - total_emp_dialog
            texto_declarado = input_declarado.text().strip()
            if not texto_declarado:
                QMessageBox.warning(dialog, "Campo obligatorio",
                    "Debés ingresar el efectivo contado en caja para poder cerrar.")
                input_declarado.setFocus()
                return
            try:
                monto_declarado = float(texto_declarado.replace(".", "").replace(",", "."))
            except ValueError:
                QMessageBox.warning(dialog, "Valor inválido", "El efectivo contado ingresado no es válido.")
                return
            diferencia = monto_declarado - net_esperado
            try:
                r = requests.post(f"{API_URL}/caja/cerrar/{self.turno_actual['id']}",
                                   json={"monto_cierre": monto_declarado,
                                         "pagos_empleados": pagos_dialog}, timeout=5)
                if r.status_code == 200:
                    try:
                        requests.post(f"{API_URL}/sesiones/registrar", json={
                            "usuario_id": self.usuario_id, "nombre_cajero": self.nombre_cajero,
                            "accion": "CIERRE_CAJA",
                            "detalle": f"Vendido: ${total_vendido:.2f} | Tickets: {cant_tickets} | Dif: ${diferencia:.2f}"
                        }, timeout=3)
                    except Exception: pass
                    try:
                        import os; from datetime import datetime
                        ruta = os.path.join(os.path.expanduser("~"), "JuanaCash_Tickets",
                                            f"cierre_{datetime.now().strftime('%Y%m%d_%H%M')}.txt")
                        os.makedirs(os.path.dirname(ruta), exist_ok=True)
                        with open(ruta, "w", encoding="utf-8") as fh: fh.write(_txt_cierre(monto_declarado, diferencia))
                    except Exception: pass
                    try:
                        from datetime import datetime as _dt
                        ts = _dt.now().strftime("%d/%m/%Y %H:%M")

                        lineas_metodos = (
                            f"\n💵 Efectivo:    {_p(totales['efectivo'])}"
                            f"\n🏧 Débito:      {_p(totales['debito'])}"
                            f"\n💳 Tarjeta:     {_p(totales['tarjeta'])}"
                            f"\n📱 QR/MP:       {_p(totales['mercadopago_qr'])}"
                            f"\n🏦 Transfer.:   {_p(totales['transferencia'])}"
                            f"\n💸 Fiado:       {_p(totales['fiado'])}"
                        )
                        lista_gastos = datos_gastos.get("gastos", [])
                        if lista_gastos:
                            lineas_gastos = "\n\n🧾 *Gastos del turno:*"
                            for g in lista_gastos:
                                lineas_gastos += f"\n  • {g['descripcion']}: {_p(g['monto'])}"
                            lineas_gastos += f"\n  Total: {_p(total_gastos)}"
                        else:
                            lineas_gastos = f"\n\n🧾 Gastos: {_p(0)}"
                        if pagos_dialog:
                            lineas_emp = "\n\n👥 *Empleados:*"
                            for p in pagos_dialog:
                                lineas_emp += f"\n  • {p['nombre']}: {_p(p['monto'])}"
                            lineas_emp += f"\n  Total: {_p(total_emp_dialog)}"
                        else:
                            lineas_emp = ""
                        if abs(diferencia) < 100:
                            faltante_txt = "✅ Sin faltante"
                        elif diferencia < 0:
                            faltante_txt = f"⚠️ Faltante: {_p(abs(diferencia))}"
                        else:
                            faltante_txt = f"ℹ️ Sobra: {_p(diferencia)}"
                        if total_carne > 0 or total_fiamb > 0:
                            lineas_deptos = (
                                f"\n\n🥩 *Por departamento:*"
                                f"\n  Carnicería:   {_p(total_carne)}"
                                f"\n  Fiambrería:   {_p(total_fiamb)}"
                            )
                        else:
                            lineas_deptos = ""
                        linea_apertura = f"\n🔓 Apertura:      {_p(monto_apertura)}"
                        _metodo_emoji = {"efectivo": "💵", "transferencia": "🏦",
                                         "mercadopago_qr": "📱", "debito": "🏧", "tarjeta": "💳"}
                        if aportes_lista:
                            linea_aportes = "\n💰 *Aportes:*"
                            for _ap in aportes_lista:
                                _em = _metodo_emoji.get(_ap.get("metodo", "efectivo"), "💰")
                                linea_aportes += f"\n  {_em} {_ap.get('metodo','efectivo').capitalize()}: +{_p(_ap.get('monto',0))}"
                        else:
                            linea_aportes = ""

                        if cobros_fiado:
                            linea_cobros = "\n💳 *COBROS DE FIADO:*"
                            _waf_ef = 0.0
                            _waf_ot = 0.0
                            for _cf in cobros_fiado:
                                _met = _cf.get("metodo", "efectivo")
                                _em = _metodo_emoji.get(_met, "💰")
                                _canc = " ✅CANCELÓ DEUDA" if _cf.get("cancelado") else ""
                                if _met == "efectivo":
                                    _waf_ef += _cf.get("monto", 0)
                                    _dest = "→ cajón"
                                else:
                                    _waf_ot += _cf.get("monto", 0)
                                    _dest = "→ banco"
                                linea_cobros += f"\n  {_em} {_cf.get('cliente','?')}: {_p(_cf.get('monto',0))} {_dest}{_canc}"
                            if _waf_ef > 0:
                                linea_cobros += f"\n  💵 Subtotal cajón: {_p(_waf_ef)}"
                            if _waf_ot > 0:
                                linea_cobros += f"\n  🏦 Subtotal banco: {_p(_waf_ot)} (verificar)"
                        else:
                            linea_cobros = ""
                        linea_fiados_nuevos = ""
                        if fiados_nuevos_turno:
                            linea_fiados_nuevos = f"\n\n📝 *FIADOS ANOTADOS EN EL TURNO:*"
                            for _fn in fiados_nuevos_turno:
                                linea_fiados_nuevos += f"\n  • {_fn['cliente']}: {_p(_fn['monto'])}"
                                if _fn.get("descripcion"):
                                    linea_fiados_nuevos += f" ({_fn['descripcion']})"
                            _total_fn = sum(float(_fn["monto"]) for _fn in fiados_nuevos_turno)
                            linea_fiados_nuevos += f"\n  Total: {_p(_total_fn)}"

                        try:
                            from ui.pantallas.negocio_config import leer_nombre_negocio, leer_numeros_reporte
                            _nombre_neg = leer_nombre_negocio()
                            _nums_rep   = leer_numeros_reporte()
                        except Exception:
                            _nombre_neg = "JUANA CASH"
                            _nums_rep   = ["2634670678", "2634633099", "2634633067"]
                        msg_wa = (
                            f"🏪 *CIERRE DE CAJA — {_nombre_neg}*\n"
                            f"📅 {ts}  |  👤 {getattr(self, 'nombre_cajero', '?')}\n"
                            f"\n🎫 Tickets: {cant_tickets}  |  Prom: {_p(ticket_prom)}"
                            f"\n{'─'*24}"
                            + lineas_metodos +
                            f"\n{'─'*24}"
                            f"\n📊 Total vendido: {_p(total_vendido)}"
                            f"\n📉 Gastos:        -{_p(total_gastos)}"
                            f"\n📈 Neto:           {_p(total_vendido - total_gastos)}"
                            + lineas_deptos
                            + lineas_gastos
                            + lineas_emp +
                            f"\n{'─'*24}"
                            + linea_apertura
                            + linea_aportes
                            + linea_cobros
                            + linea_fiados_nuevos +
                            f"\n{'─'*24}"
                            f"\n💵 Ef. esperado:  {_p(net_esperado)}"
                            f"\n💵 Ef. contado:   {_p(monto_declarado)}"
                            f"\n{faltante_txt}"
                        )
                        for num in _nums_rep:
                            try:
                                requests.post("http://127.0.0.1:3001/send",
                                             json={"phone": num, "message": msg_wa}, timeout=5)
                            except Exception:
                                pass
                    except Exception: pass
                    dialog.accept()
                    self.turno_actual = None
                    self.lbl_estado.setText("⚪ Caja cerrada")
                    self.lbl_estado.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 15px; font-weight: bold;")
                    self._card_barra.setStyleSheet(f"background: {DANGER}; border-radius: 4px;")
                    self.lbl_apertura.setText("")
                    self.lbl_total_caja.setText("Total acumulado: $0")
                    self._pagos_empleados_guardados = []
                    self.btn_abrir.setEnabled(True); self.btn_cerrar.setEnabled(False)
                    self.btn_aporte.setEnabled(False)
                    for lbl in self.cards_metodo.values(): lbl.setText("$0")
                    self.lbl_ef_caja.setText("💵 Efectivo en caja: —")
                    color_dif = "OK" if abs(diferencia) < 100 else "REVISAR"
                    QMessageBox.information(self, "Caja cerrada",
                        f"Cierre confirmado\n{color_dif} Diferencia: ${diferencia:+.2f}\n"
                        f"Tickets: {cant_tickets} | Promedio: ${ticket_prom:,.2f}")
            except Exception:
                QMessageBox.critical(dialog, "Error", "No se puede conectar al servidor")

        btn_ok.clicked.connect(confirmar_cierre)
        dialog.exec()


    def registrar_aporte(self):
        if not self.turno_actual:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("💰 Aporte de caja")
        dialog.setMinimumWidth(340)
        dialog.setStyleSheet(f"background: {BG_CARD}; color: {TEXT_MAIN};")
        lay = QVBoxLayout(dialog)
        lay.setSpacing(12)
        lay.setContentsMargins(24, 20, 24, 20)

        titulo = QLabel("💰 Aporte de caja")
        titulo.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
        titulo.setStyleSheet(f"color: {TEXT_MAIN}; background: transparent;")
        lay.addWidget(titulo)

        sub = QLabel("Solo aportes en efectivo afectan el cajón. Transferencia/QR se registra como información.")
        sub.setWordWrap(True)
        sub.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px; background: transparent;")
        lay.addWidget(sub)

        lbl_met = QLabel("Método:")
        lbl_met.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 13px; background: transparent;")
        lay.addWidget(lbl_met)
        combo_metodo = QComboBox()
        combo_metodo.addItems(["💵 Efectivo", "🏦 Transferencia", "📱 QR / Mercado Pago", "🏧 Débito"])
        combo_metodo.setFixedHeight(38)
        combo_metodo.setStyleSheet(f"QComboBox {{ background: {BG_MAIN}; border: 3px solid {BORDER}; border-radius: 8px; padding: 6px 12px; color: {TEXT_MAIN}; }} QComboBox::drop-down {{ border: none; }}")
        lay.addWidget(combo_metodo)

        lbl_m = QLabel("Monto ($):")
        lbl_m.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 13px; background: transparent;")
        lay.addWidget(lbl_m)
        inp_monto = QLineEdit()
        inp_monto.setFixedHeight(46)
        inp_monto.setFont(QFont("Segoe UI", 18, QFont.Weight.Bold))
        inp_monto.setStyleSheet(f"QLineEdit {{ background: {BG_MAIN}; border: 2px solid {PRIMARY}; border-radius: 10px; padding: 8px 12px; color: {TEXT_MAIN}; }}")
        lay.addWidget(inp_monto)

        lbl_d = QLabel("Descripción (opcional):")
        lbl_d.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 13px; background: transparent;")
        lay.addWidget(lbl_d)
        inp_desc = QLineEdit()
        inp_desc.setPlaceholderText("Ej: Plata del sobre")
        inp_desc.setFixedHeight(38)
        inp_desc.setStyleSheet(f"QLineEdit {{ background: {BG_MAIN}; border: 3px solid {BORDER}; border-radius: 8px; padding: 6px 12px; color: {TEXT_MAIN}; }}")
        lay.addWidget(inp_desc)

        btns = QHBoxLayout()
        btn_c = QPushButton("Cancelar")
        btn_c.setFixedHeight(40)
        btn_c.setStyleSheet(f"QPushButton {{ background: transparent; color: {TEXT_MUTED}; border: 3px solid {BORDER}; border-radius: 8px; }}")
        btn_c.clicked.connect(dialog.reject)
        btns.addWidget(btn_c)
        btn_ok = QPushButton("✅ Confirmar")
        btn_ok.setFixedHeight(40)
        btn_ok.setStyleSheet(f"QPushButton {{ background: #b45309; color: white; border-radius: 8px; font-size: 14px; font-weight: bold; }} QPushButton:hover {{ background: #92400e; }}")
        btns.addWidget(btn_ok)
        lay.addLayout(btns)

        def confirmar():
            btn_ok.setEnabled(False)
            txt = inp_monto.text().strip().replace(".", "").replace(",", ".")
            try:
                monto = float(txt)
                if monto <= 0:
                    raise ValueError
            except ValueError:
                btn_ok.setEnabled(True)
                QMessageBox.warning(dialog, "Error", "Ingresá un monto válido mayor a cero")
                return
            desc = inp_desc.text().strip() or "Aporte de caja"
            _metodo_map = {"💵 Efectivo": "efectivo", "🏦 Transferencia": "transferencia",
                           "📱 QR / Mercado Pago": "mercadopago_qr", "🏧 Débito": "debito"}
            metodo = _metodo_map.get(combo_metodo.currentText(), "efectivo")
            try:
                r = requests.post(f"{API_URL}/caja/aporte",
                                  json={"turno_id": self.turno_actual["id"], "monto": monto,
                                        "metodo": metodo, "descripcion": desc},
                                  timeout=5)
                if r.status_code == 200:
                    dialog.accept()
                    nota = "" if metodo == "efectivo" else " (no afecta el cajón)"
                    QMessageBox.information(self, "✅ Aporte registrado", f"Se registraron {_p(monto)}{nota}.")
                    self.actualizar_ventas()
                else:
                    btn_ok.setEnabled(True)
                    QMessageBox.warning(dialog, "Error", r.json().get("detail", "No se pudo registrar"))
            except Exception:
                btn_ok.setEnabled(True)
                QMessageBox.critical(dialog, "Error", "Sin conexión al servidor")

        btn_ok.clicked.connect(confirmar)
        inp_monto.returnPressed.connect(confirmar)
        inp_monto.setFocus()
        dialog.exec()

    def registrar_gasto(self):
        _p = lambda v: f"${float(v):,.0f}".replace(",", ".")

        dialog = QDialog(self)
        dialog.setWindowTitle("💸 Gastos del turno")
        dialog.setMinimumWidth(500)
        dialog.setMinimumHeight(420)
        dialog.setStyleSheet("background-color: #1a1a2e; color: white;")
        lay = QVBoxLayout(dialog)
        lay.setSpacing(10)
        lay.setContentsMargins(20, 18, 20, 16)

        # Título
        lbl_titulo = QLabel("💸 GASTOS CARGADOS EN ESTE TURNO")
        lbl_titulo.setStyleSheet("color: #9b59b6; font-size: 13px; font-weight: bold; letter-spacing: 1px;")
        lay.addWidget(lbl_titulo)

        # Tabla de gastos
        from PyQt6.QtWidgets import QTableWidget, QTableWidgetItem, QHeaderView
        tabla = QTableWidget()
        tabla.setColumnCount(4)
        tabla.setHorizontalHeaderLabels(["Hora", "Descripción", "Categoría", "Monto"])
        tabla.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        tabla.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        tabla.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        tabla.setStyleSheet("""
            QTableWidget { background: #0f3460; border: 1px solid #2a2a4a; border-radius: 8px; gridline-color: #2a2a4a; }
            QTableWidget::item { padding: 6px 8px; color: white; }
            QHeaderView::section { background: #1a1a3e; color: #a0a0b0; padding: 6px; border: none; font-size: 12px; }
        """)
        tabla.verticalHeader().setVisible(False)
        tabla.setColumnWidth(0, 60)
        tabla.setColumnWidth(2, 100)
        tabla.setColumnWidth(3, 90)
        lay.addWidget(tabla)

        # Total
        lbl_total = QLabel("Total gastos: $0")
        lbl_total.setStyleSheet("color: #e74c3c; font-size: 14px; font-weight: bold; padding: 4px 0;")
        lay.addWidget(lbl_total)

        def _cargar_gastos():
            try:
                params = {}
                apertura = self._apertura_iso()
                if apertura:
                    params["desde"] = apertura
                r = requests.get(f"{API_URL}/gastos/hoy", params=params, timeout=5)
                if r.status_code != 200:
                    return
                data = r.json()
                lista = data.get("gastos", [])
                tabla.setRowCount(len(lista))
                total = 0.0
                for i, g in enumerate(lista):
                    hora = g.get("hora", "--:--")
                    tabla.setItem(i, 0, QTableWidgetItem(hora))
                    tabla.setItem(i, 1, QTableWidgetItem(g.get("descripcion", "")))
                    tabla.setItem(i, 2, QTableWidgetItem(g.get("categoria", "")))
                    monto = float(g.get("monto", 0))
                    total += monto
                    item_m = QTableWidgetItem(_p(monto))
                    item_m.setForeground(__import__("PyQt6.QtGui", fromlist=["QColor"]).QColor("#e74c3c"))
                    tabla.setItem(i, 3, item_m)
                lbl_total.setText(f"Total gastos del turno: {_p(total)}")
                if len(lista) == 0:
                    tabla.setRowCount(1)
                    tabla.setItem(0, 0, QTableWidgetItem(""))
                    item_vacio = QTableWidgetItem("Sin gastos registrados en este turno")
                    item_vacio.setForeground(__import__("PyQt6.QtGui", fromlist=["QColor"]).QColor("#a0a0b0"))
                    tabla.setItem(0, 1, item_vacio)
            except Exception:
                pass

        _cargar_gastos()

        # Separador
        sep = QFrame(); sep.setFixedHeight(1); sep.setStyleSheet("background: #2a2a4a; border: none;")
        lay.addWidget(sep)

        # Botones
        btns_row = QHBoxLayout()
        btn_cerrar = QPushButton("Cerrar")
        btn_cerrar.setFixedHeight(40)
        btn_cerrar.setStyleSheet("QPushButton { background: transparent; color: #a0a0b0; border: 1px solid #a0a0b0; border-radius: 8px; }")
        btn_cerrar.clicked.connect(dialog.accept)
        btns_row.addWidget(btn_cerrar)

        btn_nuevo = QPushButton("➕ Agregar gasto")
        btn_nuevo.setFixedHeight(40)
        btn_nuevo.setStyleSheet("QPushButton { background: #9b59b6; color: white; border-radius: 8px; font-size: 14px; font-weight: bold; }")
        btns_row.addWidget(btn_nuevo)
        lay.addLayout(btns_row)

        def _abrir_formulario():
            dlg = QDialog(dialog)
            dlg.setWindowTitle("Nuevo gasto")
            dlg.setMinimumWidth(340)
            dlg.setStyleSheet("background-color: #1a1a2e; color: white;")
            fl = QVBoxLayout(dlg)
            fl.setSpacing(10)
            fl.setContentsMargins(20, 16, 20, 16)

            for txt in ["Descripción:", "Monto ($):", "Categoría:"]:
                fl.addWidget(_lbl := QLabel(txt))
                _lbl.setStyleSheet("color: #a0a0b0; font-size: 13px;")
                if txt == "Descripción:":
                    inp_desc = QLineEdit()
                    inp_desc.setPlaceholderText("Ej: Bolsas, nafta, insumos...")
                    inp_desc.setFixedHeight(42)
                    inp_desc.setStyleSheet("QLineEdit { background: #0f3460; border: 1px solid #9b59b6; border-radius: 8px; padding: 10px; color: white; font-size: 14px; }")
                    fl.addWidget(inp_desc)
                elif txt == "Monto ($):":
                    inp_monto = QLineEdit()
                    inp_monto.setFixedHeight(44)
                    inp_monto.setStyleSheet("QLineEdit { background: #0f3460; border: 1px solid #9b59b6; border-radius: 8px; padding: 10px; color: white; font-size: 18px; font-weight: bold; }")
                    fl.addWidget(inp_monto)
                elif txt == "Categoría:":
                    cbo = QComboBox()
                    cbo.addItems(["Insumos", "Limpieza", "Transporte", "Servicios", "Personal", "Impuestos", "Otro"])
                    cbo.setFixedHeight(40)
                    cbo.setStyleSheet("QComboBox { background: #0f3460; border: 1px solid #9b59b6; border-radius: 8px; padding: 8px; color: white; font-size: 14px; } QComboBox::drop-down { border: none; } QComboBox QAbstractItemView { background: #0f3460; color: white; selection-background-color: #9b59b6; }")
                    fl.addWidget(cbo)

            fb = QHBoxLayout()
            bc = QPushButton("Cancelar"); bc.setFixedHeight(38)
            bc.setStyleSheet("QPushButton { background: transparent; color: #a0a0b0; border: 1px solid #a0a0b0; border-radius: 8px; }")
            bc.clicked.connect(dlg.reject)
            fb.addWidget(bc)
            bo = QPushButton("✅ Registrar"); bo.setFixedHeight(38)
            bo.setStyleSheet("QPushButton { background: #9b59b6; color: white; border-radius: 8px; font-size: 14px; font-weight: bold; }")
            fb.addWidget(bo)
            fl.addLayout(fb)

            def _confirmar():
                desc = inp_desc.text().strip()
                if not desc:
                    QMessageBox.warning(dlg, "Error", "Ingresá una descripción"); return
                try:
                    monto = float(inp_monto.text().strip().replace(".", "").replace(",", "."))
                except ValueError:
                    QMessageBox.warning(dlg, "Error", "Ingresá un monto válido"); return
                if monto <= 0:
                    QMessageBox.warning(dlg, "Error", "El monto debe ser mayor a cero"); return
                try:
                    r = requests.post(f"{API_URL}/gastos/", json={
                        "descripcion": desc, "monto": monto,
                        "categoria": cbo.currentText(), "usuario_id": self.usuario_id
                    }, timeout=5)
                    if r.status_code == 200:
                        dlg.accept()
                        _cargar_gastos()
                        self.actualizar_ventas()
                except Exception:
                    QMessageBox.critical(dlg, "Error", "No se puede conectar")

            bo.clicked.connect(_confirmar)
            inp_monto.returnPressed.connect(_confirmar)
            dlg.exec()

        btn_nuevo.clicked.connect(_abrir_formulario)
        dialog.exec()

    def registrar_retiro(self):
        # ── Paso 1: PIN ───────────────────────────────────────────────────────
        dlg_pin = QDialog(self)
        dlg_pin.setWindowTitle("🔐 Retiro — PIN requerido")
        dlg_pin.setMinimumWidth(300)
        dlg_pin.setStyleSheet("background-color: #1a1a2e; color: white;")
        lay_pin = QVBoxLayout(dlg_pin)
        lay_pin.setSpacing(12)
        lay_pin.setContentsMargins(24, 20, 24, 20)

        lbl_pin_t = QLabel("Ingresá el PIN de dueño:")
        lbl_pin_t.setStyleSheet("color: #a0a0b0; font-size: 13px;")
        lay_pin.addWidget(lbl_pin_t)

        inp_pin = QLineEdit()
        inp_pin.setEchoMode(QLineEdit.EchoMode.Password)
        inp_pin.setFixedHeight(48)
        inp_pin.setStyleSheet("QLineEdit { background: #0f3460; border: 2px solid #dc2626; border-radius: 8px; padding: 10px; color: white; font-size: 20px; font-weight: bold; }")
        lay_pin.addWidget(inp_pin)

        btns_pin = QHBoxLayout()
        btn_pin_c = QPushButton("Cancelar")
        btn_pin_c.setFixedHeight(40)
        btn_pin_c.setStyleSheet("QPushButton { background: transparent; color: #a0a0b0; border: 1px solid #a0a0b0; border-radius: 8px; }")
        btn_pin_c.clicked.connect(dlg_pin.reject)
        btns_pin.addWidget(btn_pin_c)
        btn_pin_ok = QPushButton("✅ Ingresar")
        btn_pin_ok.setFixedHeight(40)
        btn_pin_ok.setStyleSheet("QPushButton { background: #dc2626; color: white; border-radius: 8px; font-size: 14px; font-weight: bold; }")
        btns_pin.addWidget(btn_pin_ok)
        lay_pin.addLayout(btns_pin)

        def verificar_pin():
            if inp_pin.text().strip() != "1961":
                QMessageBox.warning(dlg_pin, "PIN incorrecto", "El PIN ingresado no es válido.")
                inp_pin.clear()
                inp_pin.setFocus()
                return
            dlg_pin.accept()

        btn_pin_ok.clicked.connect(verificar_pin)
        inp_pin.returnPressed.connect(verificar_pin)
        inp_pin.setFocus()

        if dlg_pin.exec() != QDialog.DialogCode.Accepted:
            return

        # ── Paso 2: Monto y descripción ───────────────────────────────────────
        dlg = QDialog(self)
        dlg.setWindowTitle("💰 Retiro de dinero")
        dlg.setMinimumWidth(360)
        dlg.setStyleSheet("background-color: #1a1a2e; color: white;")
        lay = QVBoxLayout(dlg)
        lay.setSpacing(12)
        lay.setContentsMargins(24, 20, 24, 20)

        lbl_t = QLabel("💰 Retiro de dinero")
        lbl_t.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))
        lbl_t.setStyleSheet("color: #dc2626;")
        lay.addWidget(lbl_t)

        lay.addWidget(QLabel("Descripción:"))
        lay.itemAt(lay.count()-1).widget().setStyleSheet("color: #a0a0b0; font-size: 13px;")
        input_desc = QLineEdit()
        input_desc.setPlaceholderText("Ej: Retiro Lucas, pago proveedor...")
        input_desc.setFixedHeight(44)
        input_desc.setStyleSheet("QLineEdit { background: #0f3460; border: 1px solid #dc2626; border-radius: 8px; padding: 10px; color: white; font-size: 14px; }")
        lay.addWidget(input_desc)

        lbl_m = QLabel("Monto ($):")
        lbl_m.setStyleSheet("color: #a0a0b0; font-size: 13px;")
        lay.addWidget(lbl_m)
        input_monto = QLineEdit()
        input_monto.setFixedHeight(48)
        input_monto.setStyleSheet("QLineEdit { background: #0f3460; border: 2px solid #dc2626; border-radius: 8px; padding: 10px; color: white; font-size: 22px; font-weight: bold; }")
        lay.addWidget(input_monto)

        btns = QHBoxLayout()
        btn_c = QPushButton("Cancelar")
        btn_c.setFixedHeight(40)
        btn_c.setStyleSheet("QPushButton { background: transparent; color: #a0a0b0; border: 1px solid #a0a0b0; border-radius: 8px; }")
        btn_c.clicked.connect(dlg.reject)
        btns.addWidget(btn_c)
        btn_ok = QPushButton("✅ Confirmar retiro")
        btn_ok.setFixedHeight(40)
        btn_ok.setStyleSheet("QPushButton { background: #dc2626; color: white; border-radius: 8px; font-size: 14px; font-weight: bold; }")
        btns.addWidget(btn_ok)
        lay.addLayout(btns)

        def confirmar():
            desc = input_desc.text().strip() or "Retiro de caja"
            try:
                monto = float(input_monto.text().strip().replace(".", "").replace(",", "."))
            except ValueError:
                QMessageBox.warning(dlg, "Error", "Ingresá un monto válido")
                return
            if monto <= 0:
                QMessageBox.warning(dlg, "Error", "El monto debe ser mayor a cero")
                return
            try:
                requests.post(f"{API_URL}/gastos/",
                              json={"descripcion": desc, "monto": monto,
                                    "categoria": "Retiro", "usuario_id": self.usuario_id},
                              timeout=5)
            except Exception:
                pass
            # Enviar WhatsApp a los números configurados
            try:
                from datetime import datetime as _dt
                from ui.pantallas.negocio_config import leer_nombre_negocio, leer_numeros_reporte
                ts = _dt.now().strftime("%d/%m/%Y %H:%M")
                cajero = getattr(self, "nombre_cajero", "?")
                msg_wa = (
                    f"💰 *RETIRO DE CAJA — {leer_nombre_negocio()}*\n"
                    f"📅 {ts}\n"
                    f"👤 Cajero: {cajero}\n"
                    f"📝 {desc}\n"
                    f"💵 Monto: {_p(monto)}"
                )
                for num in leer_numeros_reporte():
                    try:
                        requests.post("http://127.0.0.1:3001/send",
                                      json={"phone": num, "message": msg_wa}, timeout=5)
                    except Exception:
                        pass
            except Exception:
                pass
            dlg.accept()
            QMessageBox.information(self, "✅ Retiro registrado", f"Retiro de {_p(monto)} registrado.")
            self.actualizar_ventas()

        btn_ok.clicked.connect(confirmar)
        input_monto.returnPressed.connect(confirmar)
        input_desc.setFocus()
        dlg.exec()

    def anular_venta(self, venta_id, numero):
        dialog = AnularDialog(self, numero)
        if dialog.exec():
            motivo = dialog.combo_motivo.currentText()
            password = dialog.input_password.text().strip()
            if not password:
                QMessageBox.warning(self, "Error", "Ingresá la contraseña")
                return
            try:
                r = requests.post(f"{API_URL}/ventas/{venta_id}/anular", json={
                    "motivo": motivo,
                    "password_admin": password,
                    "usuario_id": self.usuario_id
                }, timeout=5)
                if r.status_code == 200:
                    try:
                        requests.post(f"{API_URL}/sesiones/registrar", json={"usuario_id": self.usuario_id, "nombre_cajero": self.nombre_cajero, "accion": "ANULACION", "detalle": f"Ticket #{numero} — Motivo: {motivo}"}, timeout=3)
                    except Exception:
                        pass
                    _cajero = self.nombre_cajero or "Desconocido"
                    _mot = motivo
                    _num = numero
                    _total = float(r.json().get("total", 0))
                    threading.Thread(target=lambda: requests.post(
                        "http://127.0.0.1:3001/alerta-anulacion",
                        json={"cajero": _cajero, "ticket": _num, "motivo": _mot, "total": _total},
                        timeout=10
                    ), daemon=True).start()
                    QMessageBox.information(self, "✅", f"Ticket #{numero} anulado correctamente")
                    self.actualizar_ventas()
                elif r.status_code == 401:
                    QMessageBox.critical(self, "Error", "Contraseña incorrecta")
                elif r.status_code == 403:
                    QMessageBox.critical(self, "Error", "Solo admin o encargado pueden anular")
                else:
                    QMessageBox.critical(self, "Error", r.json().get("detail", "Error al anular"))
            except Exception as e:
                QMessageBox.critical(self, "Error", str(e))

    def reimprimir_ticket(self, venta_id, numero):
        try:
            r = requests.get(f"{API_URL}/ventas/{venta_id}/detalle", timeout=5)
            if r.status_code != 200:
                QMessageBox.warning(self, "Error", "No se pudo obtener el ticket")
                return
            data = r.json()
            try:
                from ui.pantallas.impresora import imprimir_ticket
                ok, msg = imprimir_ticket(
                    venta={"numero": data["numero"], "fecha": data["fecha"]},
                    items=data["items"],
                    metodo_pago=data["metodo_pago"],
                    descuento=data.get("descuento", 0),
                    recargo=data.get("recargo", 0),
                )
                if ok:
                    QMessageBox.information(self, "🖨 Impreso", f"Ticket #{numero} impreso correctamente")
                else:
                    QMessageBox.warning(self, "⚠️ Impresora", msg)
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Error al imprimir:\n{str(e)}")
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def reenviar_whatsapp_ticket(self, venta_id, numero, parent=None):
        from PyQt6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLineEdit
        ventana = parent or self
        try:
            r = requests.get(f"{API_URL}/ventas/{venta_id}/detalle", timeout=5)
            if r.status_code != 200:
                QMessageBox.warning(ventana, "Error", "No se pudo obtener la venta")
                return
            data = r.json()
        except Exception as e:
            QMessageBox.critical(ventana, "Error", str(e))
            return

        from ui.pantallas.whatsapp_ticket import servidor_activo, formatear_ticket_whatsapp, enviar_ticket_whatsapp
        if not servidor_activo():
            QMessageBox.warning(ventana, "WhatsApp", "❌ Servidor WhatsApp no activo")
            return

        dlg = QDialog(ventana)
        dlg.setWindowTitle(f"📱 Reenviar ticket #{numero} por WhatsApp")
        dlg.setMinimumWidth(360)
        dlg.setStyleSheet(f"background: {BG_CARD}; color: {TEXT_MAIN};")
        lay = QVBoxLayout(dlg)
        lay.setSpacing(10)
        lay.setContentsMargins(20, 18, 20, 18)

        lbl_info = QLabel(f"Ticket #{numero}  •  Total: {_p(data['total'])}  •  {data['fecha'][:16]}")
        lbl_info.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px; background: transparent;")
        lay.addWidget(lbl_info)

        lbl_tel = QLabel("Número de WhatsApp (con código de país, sin +):")
        lbl_tel.setStyleSheet(f"color: {TEXT_MAIN}; font-size: 13px; background: transparent;")
        lay.addWidget(lbl_tel)

        input_tel = QLineEdit()
        input_tel.setPlaceholderText("5492634000000")
        input_tel.setFixedHeight(40)
        input_tel.setStyleSheet(f"background: {BG_MAIN}; border: 3px solid {BORDER}; border-radius: 8px; padding: 8px; color: {TEXT_MAIN}; font-size: 14px;")
        lay.addWidget(input_tel)

        lbl_status = QLabel("")
        lbl_status.setStyleSheet("font-size: 12px; background: transparent;")
        lay.addWidget(lbl_status)

        btns = QHBoxLayout()
        btn_cancel = QPushButton("Cancelar")
        btn_cancel.setFixedHeight(38)
        btn_cancel.setStyleSheet(f"QPushButton {{ background: transparent; color: {TEXT_MUTED}; border: 3px solid {BORDER}; border-radius: 8px; font-weight: bold; }}")
        btn_cancel.clicked.connect(dlg.reject)
        btns.addWidget(btn_cancel)

        btn_send = QPushButton("📤 Enviar")
        btn_send.setFixedHeight(38)
        btn_send.setStyleSheet("QPushButton { background: #25D366; color: white; border-radius: 8px; font-size: 14px; font-weight: bold; }")
        btns.addWidget(btn_send)
        lay.addLayout(btns)

        def _enviar():
            tel = input_tel.text().strip().replace("+", "").replace(" ", "").replace("-", "")
            if not tel or len(tel) < 8:
                lbl_status.setText("❌ Ingresá un número válido")
                lbl_status.setStyleSheet("color: #e94560; font-size: 12px; background: transparent;")
                return
            btn_send.setEnabled(False)
            lbl_status.setText("Enviando...")
            lbl_status.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px; background: transparent;")
            texto = formatear_ticket_whatsapp(
                {"numero": data["numero"], "total": data["total"]},
                data["items"],
                metodo_pago=data.get("metodo_pago", ""),
                descuento=data.get("descuento", 0),
                recargo=data.get("recargo", 0),
            )
            ok, resp = enviar_ticket_whatsapp(tel, texto)
            if ok:
                lbl_status.setText("✅ Ticket enviado correctamente")
                lbl_status.setStyleSheet("color: #27ae60; font-size: 12px; background: transparent;")
                btn_send.setEnabled(False)
            else:
                lbl_status.setText(f"❌ {resp}")
                lbl_status.setStyleSheet("color: #e94560; font-size: 12px; background: transparent;")
                btn_send.setEnabled(True)

        btn_send.clicked.connect(_enviar)
        dlg.exec()

    def _apertura_iso(self):
        """Retorna la hora de apertura del turno en ISO (hora local).
        El backend ya guarda apertura en hora local con datetime.now()."""
        ap = (self.turno_actual or {}).get("apertura", "")
        if ap and len(ap) >= 16:
            return ap[:16].replace(" ", "T") + ":00"
        return None

    def actualizar_ventas(self):
        try:
            apertura = self._apertura_iso()
            # Si el turno abrió en un día anterior, limitar la vista a las 00:00 de hoy.
            # Esto evita acumular ventas de días anteriores cuando el turno no fue cerrado.
            if apertura:
                from datetime import datetime as _dtn, date as _date
                try:
                    ap_dt = _dtn.fromisoformat(apertura)
                    hoy_inicio = _dtn.combine(_date.today(), _dtn.min.time())
                    if ap_dt < hoy_inicio:
                        apertura = hoy_inicio.strftime("%Y-%m-%dT%H:%M:%S")
                except Exception:
                    pass
            params = {"desde": apertura} if apertura else {}
            r = requests.get(f"{API_URL}/reportes/hoy", params=params, timeout=5)
            if r.status_code == 200:
                datos = r.json()
                total = datos.get("total_vendido", 0)
                self.lbl_total_caja.setText(f"Total acumulado: ${total:,.0f}".replace(",", "."))
                ventas = datos.get("ventas", [])
                # desglose_metodos ya suma p.monto por método, incluye cobros mixtos
                desglose = datos.get("desglose_metodos", {})
                self.ventas_data = ventas
                self.tabla.setRowCount(len(ventas))
                nombres_m = {
                    "efectivo":       "💵 Efectivo",
                    "debito":         "🏧 Débito",
                    "tarjeta":        "💳 Tarjeta",
                    "mercadopago_qr": "📱 QR/MP",
                    "transferencia":  "🏦 Transf.",
                    "fiado":          "💸 Fiado",
                }
                for i, v in enumerate(ventas):
                    self.tabla.setItem(i, 0, QTableWidgetItem(v["numero"]))
                    item_total = QTableWidgetItem(f"${float(v['total']):,.0f}".replace(",", "."))
                    if v.get("estado") == "anulada":
                        item_total.setForeground(Qt.GlobalColor.red)
                    self.tabla.setItem(i, 1, item_total)
                    metodo = v.get("metodo_pago", "efectivo")
                    metodo_sec = v.get("metodo_secundario")
                    monto_sec = float(v.get("monto_secundario", 0))
                    if metodo_sec and monto_sec > 0:
                        nombres_c = {"efectivo": "💵Ef", "debito": "🏧Déb", "tarjeta": "💳Tarj",
                                     "mercadopago_qr": "📱QR", "transferencia": "🏦Tr", "fiado": "💸Fiado"}
                        metodo_str = f"{nombres_c.get(metodo, metodo)}+{nombres_c.get(metodo_sec, metodo_sec)}"
                    else:
                        metodo_str = nombres_m.get(metodo, metodo)
                    self.tabla.setItem(i, 2, QTableWidgetItem(metodo_str))

                    origen = v.get("origen", "mostrador")
                    if origen == "celular":
                        item_origen = QTableWidgetItem("📱 Celular")
                        item_origen.setForeground(Qt.GlobalColor.cyan)
                    else:
                        item_origen = QTableWidgetItem("🖥 Mostrador")
                        item_origen.setForeground(Qt.GlobalColor.lightGray)
                    self.tabla.setItem(i, 3, item_origen)

                    estado = v.get("estado", "completada")
                    item_estado = QTableWidgetItem("✅ OK" if estado == "completada" else "🚫 Anulada")
                    item_estado.setForeground(Qt.GlobalColor.green if estado == "completada" else Qt.GlobalColor.red)
                    self.tabla.setItem(i, 4, item_estado)
                    self.tabla.setItem(i, 5, QTableWidgetItem(v["fecha"][11:16]))
                    if estado == "completada":
                        btn_anular = QPushButton("🚫 Anular")
                        btn_anular.setFixedHeight(26)
                        btn_anular.setStyleSheet("QPushButton { background: #e94560; color: white; border-radius: 4px; font-size: 11px; padding: 0 6px; }")
                        btn_anular.clicked.connect(lambda _, vid=v["id"], num=v["numero"]: self.anular_venta(vid, num))
                        self.tabla.setCellWidget(i, 6, btn_anular)
                    else:
                        self.tabla.setCellWidget(i, 6, None)
                    btn_reimp = QPushButton("🖨")
                    btn_reimp.setFixedHeight(26)
                    btn_reimp.setToolTip("Reimprimir ticket")
                    btn_reimp.setStyleSheet("QPushButton { background: #374151; color: white; border-radius: 4px; font-size: 13px; } QPushButton:hover { background: #4b5563; }")
                    btn_reimp.clicked.connect(lambda _, vid=v["id"], num=v["numero"]: self.reimprimir_ticket(vid, num))
                    self.tabla.setCellWidget(i, 7, btn_reimp)

                    btn_wa = QPushButton("📱")
                    btn_wa.setFixedHeight(26)
                    btn_wa.setToolTip("Reenviar ticket por WhatsApp")
                    btn_wa.setStyleSheet(f"QPushButton {{ background: #25D366; color: white; border-radius: 4px; font-size: 13px; }}")
                    btn_wa.clicked.connect(lambda _, vid=v["id"], num=v["numero"]: self.reenviar_whatsapp_ticket(vid, num))
                    self.tabla.setCellWidget(i, 8, btn_wa)
                # Cards por método — usa desglose del server (correcto con cobros mixtos)
                for key, lbl in self.cards_metodo.items():
                    lbl.setText(f"${float(desglose.get(key, 0)):,.0f}".replace(",", "."))
                try:
                    g_params = {"desde": apertura} if apertura else {}
                    r_gastos = requests.get(f"{API_URL}/gastos/hoy", params=g_params, timeout=5)
                    total_gastos = float(r_gastos.json().get("total", 0)) if r_gastos.status_code == 200 else 0
                except Exception:
                    total_gastos = 0
                monto_apertura = float((self.turno_actual or {}).get("monto_apertura", 0))
                total_aportes = 0.0
                turno_id = (self.turno_actual or {}).get("id")
                _apertura_str = self._apertura_iso()
                if turno_id:
                    try:
                        r_ap = requests.get(f"{API_URL}/caja/aportes/{turno_id}", timeout=3)
                        if r_ap.status_code == 200:
                            _ap_data = r_ap.json()
                            total_aportes = float(_ap_data.get("total_efectivo", _ap_data.get("total", 0)))
                    except Exception:
                        pass
                cobros_fiado_ef = 0.0
                if _apertura_str:
                    try:
                        from datetime import datetime as _dtn
                        _hasta_cf = _dtn.now().strftime("%Y-%m-%dT%H:%M:%S")
                        r_cf = requests.get(f"{API_URL}/fiados/cobros-turno",
                                            params={"desde": _apertura_str, "hasta": _hasta_cf}, timeout=3)
                        if r_cf.status_code == 200:
                            cobros_fiado_ef = float(r_cf.json().get("total_efectivo", 0))
                    except Exception:
                        pass
                ef_caja = monto_apertura + total_aportes + cobros_fiado_ef + float(desglose.get("efectivo", 0)) - total_gastos
                self.lbl_ef_caja.setText(f"💵 Efectivo en caja: {_p(ef_caja)}")
        except Exception:
            pass

