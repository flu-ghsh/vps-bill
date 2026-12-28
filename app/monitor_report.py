"""Formatting for on-demand ICMP reports, grouped by VPS rather than address."""
from html import escape

GROUPS = (("🟠", "Частично доступны"), ("🔴", "Недоступны"), ("🟢", "Доступны"), ("⚪", "Без DNS/IP"))


def render_report(servers, statuses, *, fallback=False):
    groups = {icon: [] for icon, _ in GROUPS}
    # The caller supplies one primary row followed by its optional secondary row.
    # Never group by name: different VPS may have identical names.
    blocks = []
    for server, (status, resolved) in zip(servers, statuses, strict=True):
        if not server.get('_secondary') or not blocks:
            blocks.append((str(server['name']), []))
        blocks[-1][1].append((server, status, resolved))
    for name, entries in blocks:
        icons = {status.split()[0] for _, status, _ in entries} - {'⚪'}
        icon = '🟠' if {'🔴', '🟢'} <= icons else '🔴' if '🔴' in icons else '🟢' if '🟢' in icons else '⚪'
        lines = []
        for server, status, resolved in entries:
            target = str(server.get('ip') or '').strip()
            role = 'Доп.' if server.get('_secondary') else 'Осн.'
            address = target
            if resolved and resolved != target:
                address = resolved if target == name else f'{target} → {resolved}'
            line = f'{escape(status.split()[0])} {role}'
            if address:
                line += f' — <code>{escape(address)}</code>'
            line += f' — {escape(status.split(" ", 1)[1])}'
            lines.append(line)
        heading = f'<b>{escape(name)}</b>'
        rich = heading + '<ul>' + ''.join(f'<li>{line}</li>' for line in lines) + '</ul>'
        plain = heading + '\n' + '\n'.join(lines)
        groups[icon].append((rich, plain))
    summary = ' · '.join(f'{icon} {label}: <b>{len(groups[icon])}</b>' for icon, label in GROUPS)
    note = 'Ping проверяет ICMP. Один доступный адрес подтверждает доступность по этому пути; отсутствие ответа по обоим не доказывает выключение VPS.'
    pages = []
    current, size = [], 0
    for icon, label in GROUPS:
        for rich, plain in groups[icon]:
            cost = max(len(rich), len(plain)) + 100
            if fallback and current and size + cost > 2700:
                pages.append(current)
                current, size = [], 0
            current.append((icon, rich, plain))
            size += cost
    if current or not pages:
        pages.append(current)
    for index, page in enumerate(pages):
        title = 'Проверка доступности · Ping' + (f' ({index+1}/{len(pages)})' if len(pages)>1 else '')
        rich = f'<h1>{title}</h1><table bordered striped compact><tr><th>Статус</th><th>VPS</th></tr>'
        rich += ''.join(f'<tr><td>{icon} {label}</td><td>{len(groups[icon])}</td></tr>' for icon,label in GROUPS)
        rich += '</table><hr/>'
        plain = f'<b>{title}</b>\n\n{summary}\n'
        for icon, label in GROUPS:
            rows = [(r,p) for key,r,p in page if key == icon]
            if not rows:
                continue
            heading = f'{icon} {label} · {len(rows)}'
            body = '<ul>' + ''.join(f'<li>{r}</li>' for r,_ in rows) + '</ul>'
            rich += f'<details><summary>{heading}</summary>{body}</details>' if icon in {'🟢', '⚪'} else f'<h2>{heading}</h2>{body}'
            plain += f'\n<b>{heading}</b>\n' + '\n\n'.join('• '+p for _,p in rows) + '\n'
        rich += f'<p><i>{note}</i></p>'
        plain += f'\n<i>{note}</i>'
        yield rich, plain
