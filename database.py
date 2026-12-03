import sqlite3
from contextlib import contextmanager
from pathlib import Path
import os
DB = Path(os.environ.get('SPORT_DB', 'sports.sqlite3'))
SCHEMA = '''
CREATE TABLE IF NOT EXISTS competitions(id INTEGER PRIMARY KEY, title TEXT NOT NULL, date TEXT NOT NULL, venue TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('Предстоящее','Завершено')));
CREATE TABLE IF NOT EXISTS teams(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL);
CREATE TABLE IF NOT EXISTS participants(id INTEGER PRIMARY KEY, name TEXT NOT NULL, team_id INTEGER REFERENCES teams(id));
CREATE TABLE IF NOT EXISTS schedule(id INTEGER PRIMARY KEY, competition_id INTEGER NOT NULL REFERENCES competitions(id), time TEXT NOT NULL, event TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS results(id INTEGER PRIMARY KEY, competition_id INTEGER NOT NULL REFERENCES competitions(id), participant_id INTEGER NOT NULL REFERENCES participants(id), seconds REAL NOT NULL CHECK(seconds>0), UNIQUE(competition_id, participant_id));
'''
@contextmanager
def connect(path=None):
    with sqlite3.connect(path or DB) as c:
        c.row_factory = sqlite3.Row
        c.execute('PRAGMA foreign_keys=ON')
        yield c
    c.close()
def init(path=None):
    with connect(path) as c: c.executescript(SCHEMA)
def seed(path=None):
    init(path)
    with connect(path) as c:
        if c.execute('SELECT count(*) FROM competitions').fetchone()[0]: return
        c.executemany('INSERT INTO competitions(title,date,venue,status) VALUES(?,?,?,?)', [('Кубок стадиона: 100 м','2026-11-28','Стадион Север','Завершено'),('Зимний спринт: 100 м','2026-12-19','Манеж Восток','Предстоящее')])
        c.executemany('INSERT INTO teams(name) VALUES(?)', [('Вектор',),('Орион',)])
        c.executemany('INSERT INTO participants(name,team_id) VALUES(?,?)', [('Участник 01',1),('Участник 02',2),('Участник 03',1),('Участник 04',None)])
        c.executemany('INSERT INTO schedule(competition_id,time,event) VALUES(?,?,?)', [(1,'10:00','Регистрация'),(1,'11:00','Финальный забег'),(2,'09:30','Регистрация'),(2,'10:30','Забег на 100 м')])
        c.executemany('INSERT INTO results(competition_id,participant_id,seconds) VALUES(?,?,?)', [(1,1,12.41),(1,2,11.98),(1,3,12.41),(1,4,13.07)])
def standings(c, comp):
    rows=c.execute('SELECT p.name, COALESCE(t.name, \'Без команды\') AS team,r.seconds FROM results r JOIN participants p ON p.id=r.participant_id LEFT JOIN teams t ON t.id=p.team_id WHERE competition_id=? ORDER BY seconds,p.id',(comp,)).fetchall()
    result=[]; prev=None; rank=0
    for i,r in enumerate(rows,1):
        if r['seconds']!=prev: rank=i
        result.append((rank,r['name'],r['team'],r['seconds'])); prev=r['seconds']
    return result
