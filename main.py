from flask import Flask, request, jsonify
import os
import io
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseUpload

app = Flask(__name__)

# === ⚙️ الإعدادات (ستُملأ لاحقًا من متغيرات البيئة) ===
EMAIL_TO = os.environ.get("EMAIL_TO")
EMAIL_FROM = os.environ.get("EMAIL_FROM")
EMAIL_PASSWORD = os.environ.get("EMAIL_PASSWORD")
DRIVE_FOLDER_ID = os.environ.get("DRIVE_FOLDER_ID")
CREDENTIALS_PATH = "credentials.json"

@app.route('/webhook', methods=['POST'])
def handle_form():
    try:
        # جمع البيانات النصية
        data = {
            'nombre': request.form.get('nombre', '—'),
            'telefono': request.form.get('telefono', '—'),
            'email': request.form.get('email', '—'),
            'tipos': request.form.get('tipos', '—'),
            'codigo_postal': request.form.get('codigo_postal', '—'),
            'barrio': request.form.get('barrio', '—'),
            'urgencia': request.form.get('urgencia', '—'),
            'descripcion': request.form.get('descripcion', '—'),
        }

        # رفع الصور إلى Google Drive
        image_links = []
        fotos = request.files.getlist('fotos')
        if fotos and fotos[0].filename:
            creds = Credentials.from_service_account_file(CREDENTIALS_PATH)
            service = build('drive', 'v3', credentials=creds)

            for i, foto in enumerate(fotos):
                if foto.filename:
                    content = foto.read()
                    filename = f"{data['nombre'].replace(' ', '_')}_foto_{i+1}_{foto.filename}"
                    
                    file_metadata = {'name': filename, 'parents': [DRIVE_FOLDER_ID]}
                    media = MediaIoBaseUpload(io.BytesIO(content), mimetype=foto.mimetype, resumable=True)
                    uploaded_file = service.files().create(body=file_metadata, media_body=media, fields='id').execute()
                    
                    # جعل الملف مرئيًا للجميع
                    service.permissions().create(
                        fileId=uploaded_file.get('id'),
                        body={'role': 'reader', 'type': 'anyone'}
                    ).execute()
                    
                    link = f"https://drive.google.com/file/d/{uploaded_file.get('id')}/view"
                    image_links.append(link)

        # إرسال بريد إلكتروني
        body = f"""
¡Nueva solicitud de tasación con fotos!

Nombre: {data['nombre']}
Teléfono: {data['telefono']}
Email: {data['email']}
Tipos: {data['tipos']}
Ubicación: {data['codigo_postal']} - {data['barrio']}
Urgencia: {data['urgencia']}
Descripción: {data['descripcion']}

Fotos en Google Drive:
{chr(10).join(f'- {link}' for link in image_links) if image_links else 'No se subieron fotos.'}
        """

        msg = MIMEMultipart()
        msg['From'] = EMAIL_FROM
        msg['To'] = EMAIL_TO
        msg['Subject'] = f"📸 Nueva tasación: {data['nombre']} - {data['telefono']}"
        msg.attach(MIMEText(body, 'plain'))

        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(EMAIL_FROM, EMAIL_PASSWORD)
        server.sendmail(EMAIL_FROM, EMAIL_TO, msg.as_string())
        server.quit()

        return jsonify({"status": "success"}), 200

    except Exception as e:
        print("Error:", str(e))
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True)