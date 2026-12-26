"""Shared diagnostic CTA for generated public Journal articles."""

CSS = """.lafs-journal-diagnosis{margin:16px 0 12px;line-height:1.7}.lafs-journal-diagnosis p{margin:0 0 7px;font-size:14px;color:#76543a}.lafs-journal-diagnosis a{display:inline-flex!important;align-items:center;justify-content:center;min-height:44px;padding:9px 16px!important;border:1px solid #a44700!important;border-radius:8px;background:transparent!important;color:#854700!important;font-size:14px!important;font-weight:700;text-decoration:none;box-sizing:border-box;max-width:100%}.lafs-journal-diagnosis a:hover{background:#fff5e4!important}.lafs-journal-diagnosis a:focus-visible{outline:2px solid #a44700;outline-offset:3px}@media(max-width:600px){.lafs-journal-diagnosis a{width:100%}}"""


def add_diagnosis_cta(s):
    # Remove any CTA inherited from the seed article or a prior decoration.
    # Published candidates use the homepage's delegated diagnosis_click tracking.
    for node in s.select('.lafs-journal-diagnosis,#lafs-journal-diagnosis-style,#lafs-journal-diagnosis-tracking'):
        node.decompose()
    cta = s.select_one('.journal-cta-copy') or s.select_one('.journal-cta')
    if cta is None:
        raise ValueError('Missing Journal consultation CTA')
    contacts = [link for link in cta.select('a[href]') if link['href'].endswith('#contact')]
    if len(contacts) != 1:
        raise ValueError('Unexpected Journal consultation links')
    block = s.new_tag('div', attrs={'class': 'lafs-journal-diagnosis'})
    note = s.new_tag('p'); note.string = 'まずは自社の課題を整理したい方へ。'
    link = s.new_tag('a', href='https://lafstyle.jp/diagnosis/', attrs={'data-lafs-journal-diagnosis': ''})
    link.string = '無料マーケティング診断を受ける'
    block.append(note); block.append(link)
    contacts[0].insert_after(block)
    style = s.new_tag('style', id='lafs-journal-diagnosis-style'); style.string = CSS
    s.head.append(style)
