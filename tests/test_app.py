import tempfile,unittest,sqlite3
from pathlib import Path
from urllib.parse import parse_qs
import database as db
from app import save,get_page
class SportsTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.path=Path(self.temp.name)/'test.sqlite3';db.init(self.path)
    def tearDown(self): self.temp.cleanup()
    def post(self,path,**kwargs):
        with db.connect(self.path) as c: save(c,path,{k:[str(v)] for k,v in kwargs.items()})
    def count(self,table):
        with db.connect(self.path) as c:return c.execute(f'SELECT count(*) FROM {table}').fetchone()[0]
    def test_empty(self):
        with db.connect(self.path) as c: self.assertIn('Записей нет',get_page(c,'/',{})[1])
    def test_create_competition(self):
        self.post('/competitions',title='Спринт',date='2026-12-19',venue='Манеж',status='Предстоящее');self.assertEqual(self.count('competitions'),1)
    def test_edit_competition(self):
        db.seed(self.path);self.post('/competitions',id=2,title='Кубок',date='2026-12-20',venue='Манеж',status='Завершено')
        with db.connect(self.path) as c:self.assertEqual(c.execute('SELECT title FROM competitions WHERE id=2').fetchone()[0],'Кубок')
    def test_team(self):
        self.post('/teams',name='Комета');self.assertEqual(self.count('teams'),1)
    def test_participant(self):
        self.post('/teams',name='Комета');self.post('/participants',name='Участник 10',team_id=1);self.assertEqual(self.count('participants'),1)
    def test_schedule(self):
        db.seed(self.path);self.post('/schedule',competition_id=1,time='12:00',event='Награждение');self.assertEqual(self.count('schedule'),5)
    def test_result_upsert(self):
        db.seed(self.path);self.post('/results',competition_id=1,participant_id=1,seconds=11.5);self.assertEqual(self.count('results'),4)
        with db.connect(self.path) as c:self.assertEqual(db.standings(c,1)[0][1],'Участник 01')
    def test_ties(self):
        db.seed(self.path)
        with db.connect(self.path) as c:self.assertEqual([x[0] for x in db.standings(c,1)],[1,2,2,4])
    def test_invalid_time(self):
        db.seed(self.path)
        with self.assertRaises(ValueError):self.post('/results',competition_id=1,participant_id=1,seconds=-1)
    def test_foreign_key(self):
        with self.assertRaises(sqlite3.IntegrityError):self.post('/participants',name='Участник 10',team_id=99)
    def test_filter(self):
        db.seed(self.path)
        with db.connect(self.path) as c:
            html=get_page(c,'/competitions',{'status':['Предстоящее']})[1];self.assertIn('Зимний спринт',html);self.assertNotIn('Кубок стадиона',html)
    def test_seed_persistence(self):
        db.seed(self.path);db.seed(self.path);self.assertEqual(self.count('results'),4)
if __name__=='__main__':unittest.main()
