from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs
from html import escape
from datetime import date, time
from pathlib import Path
import argparse, math, sqlite3
import database as db

def e(s): return escape(str(s), quote=True)
def table(headers, rows):
    return '<table><thead><tr>'+''.join(f'<th>{e(x)}</th>' for x in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td>{x}</td>' for x in r)+'</tr>' for r in rows)+'</tbody></table>' if rows else '<p class="empty">Записей нет.</p>'
def field(name,label,kind='text',value='',extra=''):
    return f'<label>{e(label)}<input name="{name}" type="{kind}" value="{e(value)}" required {extra}></label>'
def select(name,label,options,chosen=None):
    return f'<label>{e(label)}<select name="{name}">'+''.join(f'<option value="{e(k)}"'+(' selected' if str(k)==str(chosen) else '')+f'>{e(v)}</option>' for k,v in options)+'</select></label>'
def form(action, fields, label='Сохранить'):
    return f'<form class="form" method="post" action="{action}">{fields}<button>{label}</button></form>'
def page(title,body):
    nav=[('/','Обзор'),('/competitions','Соревнования'),('/participants','Участники'),('/teams','Команды'),('/schedule','Расписание'),('/results','Результаты'),('/standings','Итоговая таблица')]
    return '<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+e(title)+'</title><link rel="stylesheet" href="/style.css"></head><body><header><div class="brand">SportEvent Manager</div><nav>'+''.join(f'<a href="{u}">{t}</a>' for u,t in nav)+'</nav></header><main><h1>'+e(title)+'</h1>'+body+'</main><footer>Учебный проект · Спринт на 100 метров</footer></body></html>'
def options(c, tab):
    col='title' if tab=='competitions' else 'name'
    return [(r['id'],r[col]) for r in c.execute(f'SELECT id,{col} FROM {tab} ORDER BY id')]
def get_page(c,path,q):
    comp=options(c,'competitions'); people=options(c,'participants'); teams=options(c,'teams')
    if path=='/':
        cards=''.join(f'<div class="stat"><b>{c.execute("SELECT count(*) FROM "+t).fetchone()[0]}</b><span>{label}</span></div>' for t,label in [('competitions','Соревнований'),('participants','Участников'),('teams','Команд'),('results','Результатов')])
        rows=c.execute("SELECT title,date,venue FROM competitions WHERE status='Предстоящее' ORDER BY date").fetchall()
        return 'Обзор','<p>Учет соревнований по бегу на 100 метров.</p><div class="stats">'+cards+'</div><h2>Предстоящие старты</h2>'+table(['Название','Дата','Место'],[tuple(map(e,r)) for r in rows])
    if path=='/competitions':
        query=q.get('q',[''])[0]; status=q.get('status',[''])[0]; edit=q.get('edit',[''])[0]
        filters='<form class="filter" method="get"><input name="q" placeholder="Поиск по названию" value="'+e(query)+'">'+select('status','Статус',[('','Все'),('Предстоящее','Предстоящие'),('Завершено','Завершенные')],status)+'<button>Найти</button></form>'
        rows=c.execute('SELECT * FROM competitions WHERE title LIKE ? AND (?=\'\' OR status=?) ORDER BY date',('%'+query+'%',status,status)).fetchall()
        r=c.execute('SELECT * FROM competitions WHERE id=?',(edit,)).fetchone() if edit else None
        fields=(f'<input type="hidden" name="id" value="{r["id"]}">' if r else '')+field('title','Название',value=r['title'] if r else '')+field('date','Дата','date',r['date'] if r else '')+field('venue','Место',value=r['venue'] if r else '')+select('status','Статус',[(x,x) for x in ('Предстоящее','Завершено')],r['status'] if r else None)
        return 'Соревнования',filters+table(['Название','Дата','Место','Статус','Действие'],[(*[e(r[x]) for x in ('title','date','venue','status')],f'<a href="?edit={r["id"]}">Изменить</a>') for r in rows])+'<h2>'+('Редактирование' if r else 'Новое соревнование')+'</h2>'+form(path,fields)
    if path=='/teams':
        return 'Команды',table(['Название'],[(e(v),) for _,v in teams])+'<h2>Новая команда</h2>'+form(path,field('name','Название команды'))
    if path=='/participants':
        rows=c.execute("SELECT p.name,COALESCE(t.name,'Без команды') FROM participants p LEFT JOIN teams t ON p.team_id=t.id ORDER BY p.id").fetchall()
        return 'Участники',table(['Участник','Команда'],[tuple(map(e,r)) for r in rows])+'<h2>Регистрация участника</h2>'+form(path,field('name','Имя')+select('team_id','Команда',[('','Без команды')]+teams))
    if path=='/schedule':
        rows=c.execute('SELECT c.title,s.time,s.event FROM schedule s JOIN competitions c ON c.id=s.competition_id ORDER BY c.date,s.time').fetchall()
        return 'Расписание',table(['Соревнование','Время','Этап'],[tuple(map(e,r)) for r in rows])+'<h2>Добавить этап</h2>'+form(path,select('competition_id','Соревнование',comp)+field('time','Время','time')+field('event','Этап'))
    if path=='/results':
        rows=c.execute('SELECT c.title,p.name,r.seconds FROM results r JOIN competitions c ON c.id=r.competition_id JOIN participants p ON p.id=r.participant_id ORDER BY c.date,r.seconds').fetchall()
        return 'Результаты',table(['Соревнование','Участник','Время, с'],[(e(r[0]),e(r[1]),f'{r[2]:.2f}') for r in rows])+'<h2>Ввод или обновление результата</h2>'+form(path,select('competition_id','Соревнование',comp)+select('participant_id','Участник',people)+field('seconds','Время, с','number',extra='min="0.01" step="0.01"'))
    if path=='/standings':
        chosen=q.get('competition_id',[str(comp[0][0]) if comp else ''])[0]
        rows=db.standings(c,chosen)
        return 'Итоговая таблица','<form method="get" class="filter">'+select('competition_id','Соревнование',comp,chosen)+'<button>Показать</button></form><p>Меньшее время соответствует лучшему месту. При равном времени место одинаковое.</p>'+table(['Место','Участник','Команда','Время, с'],[(e(a),e(b),e(d),f'{s:.2f}') for a,b,d,s in rows])
    raise KeyError(path)
def save(c,path,f):
    def val(k):
        v=f.get(k,[''])[0].strip()
        if not v or len(v)>160: raise ValueError('Заполните обязательные поля (до 160 символов).')
        return v
    if path=='/competitions':
        title=val('title'); dt=date.fromisoformat(val('date')).isoformat(); venue=val('venue'); st=val('status')
        if st not in ('Предстоящее','Завершено'): raise ValueError('Недопустимый статус.')
        if f.get('id',[''])[0]:
            cur=c.execute('UPDATE competitions SET title=?,date=?,venue=?,status=? WHERE id=?',(title,dt,venue,st,int(val('id'))))
            if cur.rowcount!=1: raise ValueError('Соревнование не найдено.')
        else: c.execute('INSERT INTO competitions(title,date,venue,status) VALUES(?,?,?,?)',(title,dt,venue,st))
    elif path=='/teams': c.execute('INSERT INTO teams(name) VALUES(?)',(val('name'),))
    elif path=='/participants': c.execute('INSERT INTO participants(name,team_id) VALUES(?,?)',(val('name'),int(f['team_id'][0]) if f.get('team_id',[''])[0] else None))
    elif path=='/schedule': c.execute('INSERT INTO schedule(competition_id,time,event) VALUES(?,?,?)',(int(val('competition_id')),time.fromisoformat(val('time')).strftime('%H:%M'),val('event')))
    elif path=='/results':
        sec=float(val('seconds'))
        if not math.isfinite(sec) or sec<0.01 or sec>86400 or abs(sec-round(sec,2))>1e-8: raise ValueError('Введите положительное время с точностью до сотых секунды.')
        c.execute('INSERT INTO results(competition_id,participant_id,seconds) VALUES(?,?,?) ON CONFLICT(competition_id,participant_id) DO UPDATE SET seconds=excluded.seconds',(int(val('competition_id')),int(val('participant_id')),sec))
    else: raise KeyError(path)
class Handler(BaseHTTPRequestHandler):
    def response(self,html,status=200,ctype='text/html; charset=utf-8'):
        data=html.encode(); self.send_response(status);self.send_header('Content-Type',ctype);self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
    def do_GET(self):
        u=urlparse(self.path)
        if u.path=='/style.css': return self.response((Path(__file__).parent/'static/style.css').read_text(),ctype='text/css; charset=utf-8')
        try:
            with db.connect() as c: title,body=get_page(c,u.path,parse_qs(u.query,keep_blank_values=True))
            self.response(page(title,body))
        except KeyError: self.response(page('Страница не найдена','<p>Перейдите в меню.</p>'),404)
    def do_POST(self):
        path=urlparse(self.path).path
        try:
            size=int(self.headers.get('Content-Length','0'))
            if size>65536: raise ValueError('Слишком большой запрос.')
            f=parse_qs(self.rfile.read(size).decode(),keep_blank_values=True)
            with db.connect() as c: save(c,path,f)
            self.send_response(303); self.send_header('Location',path);self.end_headers()
        except (ValueError,sqlite3.IntegrityError,KeyError): self.response(page('Ошибка ввода','<p>Проверьте значения полей, уникальность и наличие связанных записей.</p><a href="'+e(path)+'">Вернуться</a>'),400)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--seed',action='store_true');p.add_argument('--port',type=int,default=8000);args=p.parse_args();db.init()
    if args.seed: db.seed()
    print(f'http://127.0.0.1:{args.port}',flush=True);ThreadingHTTPServer(('127.0.0.1',args.port),Handler).serve_forever()
