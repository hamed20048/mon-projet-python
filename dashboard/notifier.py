"""
dashboard/notifier.py
======================
Envoie des notifications au responsable du cabinet :
- Alertes urgentes (SMS ou email)
- Résumé quotidien automatique
- Rapport mensuel

🔧 REMPLACER : configurer les vrais identifiants SMS/email dans .env
"""

import logging
import smtplib
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

logger = logging.getLogger(__name__)


class Notifier:
    def __init__(self):
        # 🔧 REMPLACER : charger depuis .env
        self._smtp_host   = ""    # ex: "smtp.gmail.com"
        self._smtp_port   = 587
        self._smtp_user   = ""    # ex: "cabinet@gmail.com"
        self._smtp_pass   = ""
        self._email_dest  = ""    # email du responsable
        self._sms_enabled = False # 🔧 activer avec Twilio ou autre

    def send_alert(self, niveau: str, message: str, zone: str = ""):
        """Envoi d'une alerte urgente."""
        subject = f"[ALERTE {niveau}] Cabinet Clim — {zone or 'Système'}"
        body    = (
            f"Alerte détectée le {datetime.now().strftime('%d/%m/%Y à %H:%M')}\n\n"
            f"Niveau  : {niveau}\n"
            f"Zone    : {zone or 'Système'}\n"
            f"Message : {message}\n\n"
            "— Agent CLIM-AI"
        )
        logger.warning(f"[NOTIFIER] {subject}")
        self._send_email(subject, body)

    def send_daily_summary(self, rapport: dict):
        """Résumé quotidien envoyé en fin de journée."""
        subject = f"[Résumé] Cabinet Clim — {datetime.now().strftime('%d/%m/%Y')}"
        body    = (
            f"Résumé de la journée du {rapport.get('date', '?')}\n\n"
            f"Coût agent       : {rapport.get('cout_agent_tnd', 0):.3f} TND\n"
            f"Coût classique   : {rapport.get('cout_classique_tnd', 0):.3f} TND\n"
            f"Économie réalisée: {rapport.get('economie_pct', 0):.1f}%\n"
            f"Score confort    : {rapport.get('score_confort_moy', 0):.2f}/1.0\n"
            f"Décisions prises : {rapport.get('nb_decisions', 0)}\n\n"
            "— Agent CLIM-AI"
        )
        logger.info("[NOTIFIER] Envoi résumé quotidien")
        self._send_email(subject, body)

    def _send_email(self, subject: str, body: str) -> bool:
        """
        🔧 REMPLACER : configurer SMTP réel.
        Actuellement : log uniquement (pas de vrai envoi).
        """
        if not self._smtp_user or not self._email_dest:
            logger.info(f"[EMAIL NON CONFIGURÉ] {subject}")
            logger.debug(body)
            return False

        try:
            msg             = MIMEMultipart()
            msg["From"]     = self._smtp_user
            msg["To"]       = self._email_dest
            msg["Subject"]  = subject
            msg.attach(MIMEText(body, "plain", "utf-8"))

            with smtplib.SMTP(self._smtp_host, self._smtp_port) as server:
                server.starttls()
                server.login(self._smtp_user, self._smtp_pass)
                server.sendmail(self._smtp_user, self._email_dest, msg.as_string())

            logger.info(f"Email envoyé : {subject}")
            return True
        except Exception as e:
            logger.error(f"Erreur envoi email : {e}")
            return False


# Instance singleton
_notifier: Notifier | None = None


def get_notifier() -> Notifier:
    global _notifier
    if _notifier is None:
        _notifier = Notifier()
    return _notifier
