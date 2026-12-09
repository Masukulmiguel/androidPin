import os
import sys
import threading
import time
import tkinter as tk
from tkinter import messagebox

import customtkinter as ctk

from .adb_manager import AdbManager, DeviceInfo, find_adb
from .cracker import PROFILES, Cracker

APP_TITLE = "Android PIN Remover"
APP_VERSION = "1.0.0"

STATE_LABELS = {
    "device": ("Autorizado - pronto", "#2ecc71"),
    "unauthorized": ("Não autorizado - toque em Permitir no telemóvel", "#e74c3c"),
    "offline": ("Offline - reconecte o cabo", "#e67e22"),
    "absent": ("Sem telemóvel", "#95a5a6"),
}

STATE_EMOJI = {
    "device": "●",
    "unauthorized": "●",
    "offline": "●",
    "absent": "○",
}


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.title(f"{APP_TITLE} v{APP_VERSION}")
        self.geometry("780x720")
        self.minsize(700, 640)

        self.adb = AdbManager()
        self.cracker = Cracker(self.adb)
        self.device: DeviceInfo | None = None
        self._closing = False

        self._build_ui()
        self.after(200, self._poll_devices)
        self.after(300, self._poll_events)
        self.after(500, self._check_adb)

    # ------------------------------------------------------------------ UI
    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(5, weight=1)

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=18, pady=(16, 4))
        header.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            header, text="🔐 Android PIN Remover",
            font=ctk.CTkFont(size=24, weight="bold"),
        ).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(
            header, text="Remova PIN / padrão / senha do bloqueio sem formatar",
            text_color="#9aa5b1", font=ctk.CTkFont(size=13),
        ).grid(row=1, column=0, sticky="w")

        # Device card
        dev_card = ctk.CTkFrame(self)
        dev_card.grid(row=1, column=0, sticky="ew", padx=18, pady=8)
        dev_card.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(dev_card, text="Telemóvel", font=ctk.CTkFont(weight="bold")).grid(
            row=0, column=0, sticky="w", padx=12, pady=(10, 0)
        )
        self.lbl_device = ctk.CTkLabel(dev_card, text="À procura...", anchor="w")
        self.lbl_device.grid(row=1, column=0, sticky="w", padx=12, pady=(0, 4))
        self.lbl_state = ctk.CTkLabel(dev_card, text="○ a verificar", anchor="w", text_color="#95a5a6")
        self.lbl_state.grid(row=2, column=0, sticky="w", padx=12, pady=(0, 10))

        btns = ctk.CTkFrame(dev_card, fg_color="transparent")
        btns.grid(row=0, column=1, rowspan=3, sticky="e", padx=10, pady=10)
        ctk.CTkButton(btns, text="🔄 Atualizar", width=120, command=self._manual_refresh).pack(side="left", padx=4)
        ctk.CTkButton(
            btns, text="📱 Instruções", width=120, fg_color="#34495e", hover_color="#2c3e50",
            command=self._show_instructions,
        ).pack(side="left", padx=4)

        # Options
        opt = ctk.CTkFrame(self)
        opt.grid(row=2, column=0, sticky="ew", padx=18, pady=4)
        opt.grid_columnconfigure((1, 3), weight=1)

        ctk.CTkLabel(opt, text="Tipo de bloqueio:", font=ctk.CTkFont(weight="bold")).grid(
            row=0, column=0, sticky="w", padx=12, pady=10
        )
        self.var_type = tk.StringVar(value="pin")
        ctk.CTkRadioButton(opt, text="PIN numérico", variable=self.var_type, value="pin",
                           command=self._type_changed).grid(row=0, column=1, sticky="w", padx=6)
        ctk.CTkRadioButton(opt, text="Padrão (desenho)", variable=self.var_type, value="pattern",
                           command=self._type_changed).grid(row=0, column=2, sticky="w", padx=6)

        ctk.CTkLabel(opt, text="Tamanho PIN:").grid(row=1, column=0, sticky="w", padx=12, pady=(0, 10))
        self.combo_len = ctk.CTkOptionMenu(opt, values=["3", "4", "5", "6"], width=90)
        self.combo_len.set("4")
        self.combo_len.grid(row=1, column=1, sticky="w", padx=6, pady=(0, 10))

        ctk.CTkLabel(opt, text="Perfil:").grid(row=1, column=2, sticky="e", padx=6, pady=(0, 10))
        self.combo_profile = ctk.CTkOptionMenu(opt, values=list(PROFILES.keys()), width=130)
        self.combo_profile.set("Padrao")
        self.combo_profile.grid(row=1, column=3, sticky="w", padx=6, pady=(0, 10))

        # Action row
        action = ctk.CTkFrame(self, fg_color="transparent")
        action.grid(row=3, column=0, sticky="ew", padx=18, pady=6)
        action.grid_columnconfigure(1, weight=1)

        self.btn_start = ctk.CTkButton(
            action, text="▶  INICIAR REMOÇÃO", height=46, width=240,
            font=ctk.CTkFont(size=15, weight="bold"),
            fg_color="#27ae60", hover_color="#219a52",
            command=self._start,
        )
        self.btn_start.grid(row=0, column=0, padx=(0, 8))

        self.btn_stop = ctk.CTkButton(
            action, text="⏹ Parar", height=46, width=110,
            fg_color="#c0392b", hover_color="#a93226",
            state="disabled", command=self._stop,
        )
        self.btn_stop.grid(row=0, column=1, sticky="w")

        self.btn_root = ctk.CTkButton(
            action, text="🧹 Remover bloqueio (Root)", height=46, width=200,
            fg_color="#8e44ad", hover_color="#7d3c98",
            command=self._root_remove,
        )
        self.btn_root.grid(row=0, column=2, padx=8)

        # Progress
        prog = ctk.CTkFrame(self)
        prog.grid(row=4, column=0, sticky="ew", padx=18, pady=(4, 4))
        prog.grid_columnconfigure(0, weight=1)

        self.bar = ctk.CTkProgressBar(prog)
        self.bar.set(0)
        self.bar.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 2))

        info_row = ctk.CTkFrame(prog, fg_color="transparent")
        info_row.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 4))
        info_row.grid_columnconfigure(0, weight=1)
        self.lbl_progress = ctk.CTkLabel(info_row, text="Pronto", anchor="w")
        self.lbl_progress.grid(row=0, column=0, sticky="w")
        self.lbl_eta = ctk.CTkLabel(info_row, text="", anchor="e", text_color="#9aa5b1")
        self.lbl_eta.grid(row=0, column=1, sticky="e")

        # Log
        log_card = ctk.CTkFrame(self)
        log_card.grid(row=5, column=0, sticky="nsew", padx=18, pady=(4, 14))
        log_card.grid_columnconfigure(0, weight=1)
        log_card.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(log_card, text="Registo", font=ctk.CTkFont(weight="bold")).grid(
            row=0, column=0, sticky="w", padx=10, pady=(8, 0)
        )
        self.txt_log = ctk.CTkTextbox(log_card, height=220, wrap="word",
                                      font=ctk.CTkFont(family="Consolas", size=12))
        self.txt_log.grid(row=1, column=0, sticky="nsew", padx=10, pady=(2, 10))
        self.txt_log.configure(state="disabled")

    # ------------------------------------------------------------- helpers
    def _log(self, msg: str, tag: str = ""):
        stamp = time.strftime("%H:%M:%S")
        line = f"[{stamp}] {msg}\n"
        self.txt_log.configure(state="normal")
        self.txt_log.insert("end", line)
        self.txt_log.see("end")
        self.txt_log.configure(state="disabled")

    def _check_adb(self):
        if not self.adb.ensure_adb():
            self._log("ERRO: adb nao encontrado. Instale os platform-tools.", "error")
            messagebox.showerror(
                APP_TITLE,
                "adb nao encontrado.\n\nColoque a pasta 'platform-tools' junto ao executavel.",
            )
        else:
            self._log(f"ADB: {self.adb.adb}")
            try:
                self.adb.start_server()
            except Exception as e:
                self._log(f"Aviso ao iniciar ADB: {e}")

    def _manual_refresh(self):
        self._log("Atualizacao manual...")
        self._poll_devices(force=True)

    def _type_changed(self):
        state = "normal" if self.var_type.get() == "pin" else "disabled"
        self.combo_len.configure(state=state)

    def _show_instructions(self):
        msg = (
            "COMO USAR\n\n"
            "1. Ligue o telemóvel ao PC com cabo USB.\n"
            "2. Se pedir 'Permitir depuração USB?', toque em Permitir\n"
            "   (funciona mesmo com o ecrã bloqueado na maioria dos aparelhos).\n"
            "3. Escolha PIN ou Padrão e clique INICIAR REMOÇÃO.\n"
            "4. Aguarde — após 5 erros o Android força uma espera de 30s\n"
            "   (o programa espera automaticamente).\n\n"
            "SEM DEPURAÇÃO USB?\n"
            "• Um PC Windows não consegue enviar teclas ao telemóvel sem\n"
            "  depuração USB (limitação física da porta USB).\n"
            "• Ative as Opções de programador > Depuração USB (se conseguir)\n"
            "  ou use o método NetHunter + cabo OTG do projeto original.\n\n"
            "ROOT?\n"
            "• 'Remover bloqueio (Root)' apaga o ficheiro da senha e\n"
            "  reinicia — sem formatar, mas requer root ativo."
        )
        messagebox.showinfo("Instruções", msg)

    # ------------------------------------------------------------- polling
    def _poll_devices(self, force: bool = False):
        if self._closing:
            return
        try:
            devs = self.adb.list_devices()
        except Exception as e:
            devs = []
            self._log(f"Erro ao listar dispositivos: {e}")

        primary = None
        for d in devs:
            if d.state == "device":
                primary = d
                break
        if primary is None and devs:
            primary = devs[0]

        if primary is None:
            self.device = None
            self.lbl_device.configure(text="Nenhum telemóvel detetado")
            self.lbl_state.configure(text="○ sem telemóvel — ligue o cabo USB", text_color="#95a5a6")
        else:
            label, color = STATE_LABELS.get(primary.state, (primary.state, "#95a5a6"))
            emoji = STATE_EMOJI.get(primary.state, "●")
            if self.device is None or self.device.serial != primary.serial or primary.state == "device":
                if primary.state == "device":
                    primary = self.adb.fill_info(primary)
                self.device = primary
            name = f"{self.device.brand} {self.device.model}".strip()
            if name and name != "?":
                extra = f"  ·  Android {self.device.android}" if self.device.android else ""
                self.lbl_device.configure(text=f"{name}  [{self.device.serial}]{extra}")
            else:
                self.lbl_device.configure(text=f"Dispositivo [{self.device.serial}]")
            self.lbl_state.configure(text=f"{emoji} {label}", text_color=color)

            if primary.state == "unauthorized":
                self._log("Telemóvel não autorizado — toque em 'Permitir' no ecrã do telemóvel.")
            elif primary.state == "device" and force:
                self._log(f"Pronto: {self.device.brand} {self.device.model} (Android {self.device.android})")

        self.after(2500, self._poll_devices)

    def _poll_events(self):
        if self._closing:
            return
        for kind, msg in self.cracker.drain_events():
            if kind == "success":
                self._log(f"✔ {msg}")
            elif kind == "error":
                self._log(f"✘ {msg}")
            elif kind == "warn":
                self._log(f"⚠ {msg}")
            else:
                self._log(msg)

        p = self.cracker.progress
        if self.cracker.running:
            if p.total > 0:
                frac = min(1.0, p.attempts / max(1, p.total))
                self.bar.set(frac)
            if p.cooldown_remaining > 0:
                self.lbl_progress.configure(
                    text=f"Espera… {int(p.cooldown_remaining)}s  ·  tentativa {p.attempts}/{p.total}"
                )
            else:
                self.lbl_progress.configure(text=f"{p.status}  ·  tentativa {p.attempts}/{p.total}  ·  atual: {p.current}")
            if p.attempts > 0 and p.elapsed > 0:
                rate = p.attempts / p.elapsed
                remain = max(0, p.total - p.attempts)
                eta_s = int(remain / rate) if rate > 0 else 0
                h, rem = divmod(eta_s, 3600)
                m, s = divmod(rem, 60)
                self.lbl_eta.configure(text=f"ETA {h}h {m:02d}m" if h else f"ETA {m}m {s:02d}s")
        elif self.cracker.result is not None:
            r = self.cracker.result
            if r.success:
                self.bar.set(1.0)
                self.lbl_progress.configure(text=f"✔ SUCESSO — desbloqueado: {r.pin or 'removido'}")
                self.lbl_eta.configure(text="")
            else:
                self.lbl_progress.configure(text=f"Terminado: {r.message}")
            self._finish_ui()
            self.cracker.result = None

        self.after(300, self._poll_events)

    # ------------------------------------------------------------- actions
    def _start(self):
        if self.cracker.running:
            return
        if not self.device or self.device.state != "device":
            messagebox.showwarning(
                APP_TITLE,
                "Telemóvel não autorizado.\n\n"
                "1. Ligue o cabo USB\n"
                "2. No telemóvel, toque em 'Permitir' na depuração USB\n"
                "3. Clique Atualizar",
            )
            return

        profile = PROFILES.get(self.combo_profile.get(), PROFILES["Padrao"])
        mode = self.var_type.get()
        self.btn_start.configure(state="disabled")
        self.btn_stop.configure(state="normal")
        self.btn_root.configure(state="disabled")
        self.bar.set(0)
        self.lbl_eta.configure(text="")

        if mode == "pin":
            length = int(self.combo_len.get())
            self._log(f"A iniciar bruteforce de PIN ({length} dígitos) — perfil {profile.name}…")
            self.cracker.start_pin(self.device, length, profile)
        else:
            self._log("A iniciar bruteforce de padrão (padrões comuns)…")
            self.cracker.start_pattern(self.device, profile)

    def _stop(self):
        self.cracker.stop()
        self._log("Parar pedido — a aguardar ciclo atual…")
        self.btn_stop.configure(state="disabled")

    def _finish_ui(self):
        self.btn_start.configure(state="normal")
        self.btn_stop.configure(state="disabled")
        self.btn_root.configure(state="normal")

    def _root_remove(self):
        if not self.device or self.device.state != "device":
            messagebox.showwarning(APP_TITLE, "Telemóvel não autorizado ou não ligado.")
            return
        if not messagebox.askyesno(
            "Root",
            "Vai remover o ficheiro de bloqueio e reiniciar o telemóvel\n"
            "(sem formatar). Continuar?",
        ):
            return
        self._log("A verificar root…")
        self.btn_root.configure(state="disabled")

        def work():
            if not self.adb.has_root(self.device.serial):
                self.cracker.events.put(("error", "Root não disponível neste telemóvel."))
                self.after(0, self._finish_ui)
                return
            res = self.cracker.remove_lock_via_root(self.device)
            if res.success:
                self.cracker.events.put(("info", "A reiniciar…"))
                self.adb._run(["-s", self.device.serial, "reboot"], timeout=10)
            self.after(0, self._finish_ui)

        threading.Thread(target=work, daemon=True).start()

    def destroy(self):
        self._closing = True
        try:
            self.cracker.stop()
        except Exception:
            pass
        super().destroy()


def main():
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
