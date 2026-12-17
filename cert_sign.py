"""Certificate-based PDF signatures.

Sign with a PKCS#12 identity (.pfx / .p12), create a self-signed identity, and
report on the signatures a file already carries. Signing appends to the file,
so signatures made earlier stay valid.
"""
from io import BytesIO
from pathlib import Path
import datetime
import os
import tempfile

FONTS = ('msyh.ttc', 'meiryo.ttc', 'segoeui.ttf', 'arial.ttf')


def create_identity(path, password, name, email='', organization='', years=5):
    """Write a self-signed signing identity to a password-protected .pfx file."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.hazmat.primitives.serialization import pkcs12
    from cryptography.x509.oid import NameOID
    name = name.strip()
    if not name:
        raise ValueError('请填写姓名')
    if not password:
        raise ValueError('请为证书设置密码')
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    parts = [x509.NameAttribute(NameOID.COMMON_NAME, name[:64])]
    if organization.strip():
        parts.append(x509.NameAttribute(NameOID.ORGANIZATION_NAME, organization.strip()[:64]))
    if email.strip():
        parts.append(x509.NameAttribute(NameOID.EMAIL_ADDRESS, email.strip()[:128]))
    subject = x509.Name(parts)
    now = datetime.datetime.now(datetime.timezone.utc)
    builder = (x509.CertificateBuilder().subject_name(subject).issuer_name(subject).public_key(key.public_key())
               .serial_number(x509.random_serial_number()).not_valid_before(now - datetime.timedelta(minutes=5))
               .not_valid_after(now + datetime.timedelta(days=365 * years))
               .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
               .add_extension(x509.KeyUsage(digital_signature=True, content_commitment=True, key_encipherment=False, data_encipherment=False,
                                            key_agreement=False, key_cert_sign=False, crl_sign=False, encipher_only=False, decipher_only=False), critical=True)
               .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False))
    if email.strip():
        builder = builder.add_extension(x509.SubjectAlternativeName([x509.RFC822Name(email.strip())]), critical=False)
    certificate = builder.sign(key, hashes.SHA256())
    data = pkcs12.serialize_key_and_certificates(name.encode('utf-8'), key, certificate, None, serialization.BestAvailableEncryption(password.encode('utf-8')))
    target = Path(path)
    fd, temporary = tempfile.mkstemp(suffix='.pfx', dir=target.parent)
    try:
        with os.fdopen(fd, 'wb') as out:
            out.write(data)
        os.replace(temporary, target)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return target


def load_identity(path, password):
    """Open a .pfx / .p12 file. Returns (signer, common name)."""
    from pyhanko.sign import signers
    try:
        signer = signers.SimpleSigner.load_pkcs12(pfx_file=str(path), passphrase=password.encode('utf-8') if password else None)
    except Exception:
        signer = None
    if signer is None or signer.signing_cert is None:
        raise ValueError('无法打开证书文件；请检查文件和密码')
    certificate = signer.signing_cert
    now = datetime.datetime.now(datetime.timezone.utc)
    if not certificate.not_valid_before <= now <= certificate.not_valid_after:
        raise ValueError('证书不在有效期内')
    return signer, signer_name(certificate)


def signer_name(certificate):
    native = certificate.subject.native
    for key in ('common_name', 'organization_name', 'email_address'):
        value = native.get(key)
        if value:
            return value if isinstance(value, str) else ', '.join(value)
    return certificate.subject.human_friendly


def appearance(box, lines, image=None, scale=4):
    """Picture for the visible signature: optional handwriting on the left, text on the right."""
    from PIL import Image, ImageDraw, ImageFont
    width, height = max(1, round((box[2] - box[0]) * scale)), max(1, round((box[3] - box[1]) * scale))
    picture = Image.new('RGBA', (width, height), (255, 255, 255, 0))
    draw = ImageDraw.Draw(picture)
    pad = round(3 * scale)
    left = pad
    if image is not None:
        area = (round(width * .42) - pad, height - 2 * pad)
        ink = image.convert('RGBA')
        ink.thumbnail(area, Image.LANCZOS)
        picture.alpha_composite(ink, (pad + (area[0] - ink.width) // 2, pad + (area[1] - ink.height) // 2))
        left = round(width * .42) + pad
    room = (width - left - pad, height - 2 * pad)

    def font(size):
        for name in FONTS:
            try:
                return ImageFont.truetype(name, size)
            except OSError:
                continue
        return ImageFont.load_default()
    size = round(9 * scale)
    while size > 2 * scale:
        face = font(size)
        step = round(size * 1.3)
        if step * len(lines) <= room[1] and all(draw.textlength(line, font=face) <= room[0] for line in lines):
            break
        size -= 1
    face, step = font(size), round(size * 1.3)
    y = pad + max(0, (room[1] - step * len(lines)) // 2)
    for line in lines:
        draw.text((left, y), line, font=face, fill=(23, 40, 68, 255))
        y += step
    return picture


def field_names(writer):
    from pyhanko.sign.fields import enumerate_sig_fields
    return {name for name, _, _ in enumerate_sig_fields(writer.prev, filled_status=None)}


def sign(data, target, signer, page, box, lines, image=None, reason='', location='', password=''):
    """Append a visible certificate signature to the PDF in `data` and write it to `target`."""
    from pyhanko import stamp
    from pyhanko.pdf_utils import images, layout
    from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
    from pyhanko.sign import fields, signers
    writer = IncrementalPdfFileWriter(BytesIO(data), strict=False)
    if writer.prev.encrypted:
        try:
            writer.encrypt(password or '')
        except Exception:
            raise ValueError('无法为这个加密文件签名；请先去掉加密')
    taken = field_names(writer)
    number = 1
    while f'Signature{number}' in taken:
        number += 1
    name = f'Signature{number}'
    box = tuple(round(float(value), 2) for value in box)
    fields.append_signature_field(writer, fields.SigFieldSpec(name, on_page=page, box=box))
    style = stamp.TextStampStyle(
        stamp_text='', border_width=0, background=images.PdfImage(appearance(box, lines, image)), background_opacity=1,
        background_layout=layout.SimpleBoxLayoutRule(x_align=layout.AxisAlignment.ALIGN_MID, y_align=layout.AxisAlignment.ALIGN_MID, margins=layout.Margins(0, 0, 0, 0)))
    meta = signers.PdfSignatureMetadata(field_name=name, reason=reason.strip() or None, location=location.strip() or None, md_algorithm='sha256')
    output = BytesIO()
    signers.PdfSigner(meta, signer=signer, stamp_style=style).sign_pdf(writer, output=output)
    target = Path(target)
    fd, temporary = tempfile.mkstemp(suffix='.pdf', dir=target.parent)
    try:
        with os.fdopen(fd, 'wb') as out:
            out.write(output.getvalue())
        os.replace(temporary, target)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return name


def count(reader):
    """Number of filled signature fields, read from a pypdf reader without validating anything."""
    try:
        found = 0
        for field in (reader.get_fields() or {}).values():
            if field.get('/FT') == '/Sig' and field.get('/V') is not None:
                found += 1
        return found
    except Exception:
        return 0


def report(data, password=''):
    """Describe each signature in the PDF.

    `state` is 'valid' (nothing changed since signing), 'changed' (only form
    filling or comments were added afterwards), or 'invalid'. `trusted` says
    whether the certificate chains to an authority Windows trusts.
    """
    from pyhanko.pdf_utils.reader import PdfFileReader
    from pyhanko.sign.validation import validate_pdf_signature
    from pyhanko.sign.diff_analysis import ModificationLevel
    from pyhanko_certvalidator import ValidationContext
    reader = PdfFileReader(BytesIO(data), strict=False)
    if reader.encrypted:
        reader.decrypt(password or '')
    try:
        context = ValidationContext(allow_fetching=False)
        context.certificate_registry  # touches the Windows trust list now, so a failure is caught here
    except Exception:
        context = ValidationContext(trust_roots=[], allow_fetching=False)
    results = []
    for signature in reader.embedded_signatures:
        item = {'field': signature.field_name, 'signer': '', 'time': None, 'state': 'invalid', 'trusted': False, 'reason': '', 'location': ''}
        try:
            item['signer'] = signer_name(signature.signer_cert)
            for key, label in (('reason', '/Reason'), ('location', '/Location')):
                value = signature.sig_object.get(label)
                item[key] = str(value) if value else ''
            try:
                status = validate_pdf_signature(signature, context)
            except Exception:
                status = validate_pdf_signature(signature, ValidationContext(trust_roots=[], allow_fetching=False))
            item['time'] = status.signer_reported_dt
            item['trusted'] = bool(status.trusted)
            if status.intact and status.valid:
                level = status.modification_level
                if level is None or level == ModificationLevel.NONE or level == ModificationLevel.LTA_UPDATES:
                    item['state'] = 'valid'
                elif level in (ModificationLevel.FORM_FILLING, ModificationLevel.ANNOTATIONS):
                    item['state'] = 'changed'
        except Exception:
            pass
        results.append(item)
    return results
