"""
Geração de QR Code Pix (padrão BR Code / EMV Merchant Presented QR Code)
100% offline - não depende de nenhuma API externa. Só precisa da chave
Pix do recebedor.
"""

import qrcode
from PIL import Image


def _tlv(id_campo, valor):
    """Monta um campo no formato TLV (ID + Tamanho + Valor) do padrão EMV."""
    tamanho = f"{len(valor):02d}"
    return f"{id_campo}{tamanho}{valor}"


def _crc16_ccitt(payload: str) -> str:
    """CRC16-CCITT (False), padrão usado pelo Banco Central no BR Code."""
    poly = 0x1021
    crc = 0xFFFF
    for byte in payload.encode("utf-8"):
        crc ^= (byte << 8)
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ poly) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return format(crc, "04X")


def _limpar_texto(texto: str) -> str:
    """Remove acentos/caracteres especiais simples para caber no padrão EMV (ASCII)."""
    substituicoes = str.maketrans(
        "áàâãäéèêëíìîïóòôõöúùûüçÁÀÂÃÄÉÈÊËÍÌÎÏÓÒÔÕÖÚÙÛÜÇ",
        "aaaaaeeeeiiiiooooouuuucAAAAAEEEEIIIIOOOOOUUUUC"
    )
    return texto.translate(substituicoes)


def gerar_payload_pix(chave_pix: str, valor: float, nome_recebedor: str,
                       cidade: str, txid: str = "***") -> str:
    """
    Gera a string 'Pix Copia e Cola' (payload BR Code) para um valor específico.
    chave_pix: chave Pix do barbeiro (CPF, celular, e-mail ou aleatória)
    nome_recebedor: nome que aparece no app do banco de quem vai pagar (máx 25 chars)
    cidade: cidade do recebedor (máx 15 chars)
    """
    nome_recebedor = _limpar_texto(nome_recebedor)[:25]
    cidade = _limpar_texto(cidade)[:15]
    txid = (txid or "***")[:25]

    gui = _tlv("00", "br.gov.bcb.pix")
    chave = _tlv("01", chave_pix)
    merchant_account_info = _tlv("26", gui + chave)

    payload_format = _tlv("00", "01")
    poi_method = _tlv("01", "12" if valor and valor > 0 else "11")
    mcc = _tlv("52", "0000")
    currency = _tlv("53", "986")  # BRL
    amount = _tlv("54", f"{valor:.2f}") if valor and valor > 0 else ""
    country = _tlv("58", "BR")
    merchant_name = _tlv("59", nome_recebedor or "BARBEARIA")
    merchant_city = _tlv("60", cidade or "BRASIL")
    add_data = _tlv("62", _tlv("05", txid))

    payload_sem_crc = (
        payload_format + poi_method + merchant_account_info + mcc +
        currency + amount + country + merchant_name + merchant_city +
        add_data + "6304"
    )

    crc = _crc16_ccitt(payload_sem_crc)
    return payload_sem_crc + crc


def gerar_qrcode_imagem(payload: str) -> Image.Image:
    """Gera a imagem (PIL) do QR Code a partir do payload Pix."""
    qr = qrcode.QRCode(box_size=10, border=2)
    qr.add_data(payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    return img.convert("RGB")
