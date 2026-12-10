import itertools
import unittest

from atlas_layout import generate, inside, memorial, overlap, SIDES


def example(w=3, d=3, h=3.2, faces=('frente','direita'), items=('piso','paredes','balcao','expositor'), **kw):
    return dict(nome='Teste 3D',cliente='Cliente Fictício',evento='Feira de Demonstração',
                largura=w,profundidade=d,altura=h,faces_abertas=list(faces),itens=list(items),**kw)


class LayoutTest(unittest.TestCase):
    def validate(self,s):
        w,d,h=s['volume']; limits=(w,d,h)
        self.assertTrue(all(inside(k['retangulo'],[0,0,w,d]) for k in s['implantacao']['rotas']))
        for x in s['objetos']:
            self.assertIn(x['forma'],('box','cylinder'))
            self.assertIn(x['material'],s['materiais'])
            for i, (v,u) in enumerate(zip(x['centro'],x['dimensoes'])):
                self.assertGreater(u,0)
                self.assertGreaterEqual(v-u/2,-1e-6)
                self.assertLessEqual(v+u/2,limits[i]+1e-6)
        rr=[x['retangulo'] for x in s['implantacao']['rotas']]
        obstacles=[x['retangulo'] for x in s['implantacao']['elementos'] if x['item']!='piso']
        for a,b in itertools.combinations(obstacles,2):
            cut=[max(a[0],b[0]),max(a[1],b[1]),min(a[2],b[2]),min(a[3],b[3])]
            self.assertTrue(cut[2]-cut[0]<=1e-6 or cut[3]-cut[1]<=1e-6)
        for a,b in itertools.product(obstacles,rr):
            cut=[max(a[0],b[0]),max(a[1],b[1]),min(a[2],b[2]),min(a[3],b[3])]
            self.assertTrue(cut[2]-cut[0]<=1e-6 or cut[3]-cut[1]<=1e-6)
        return s

    def test_3_by_3_corner(self):
        s=self.validate(generate(example()))
        self.assertEqual(s['volume'],[3,3,3.2])
        self.assertEqual(s['quantitativos']['area_bruta_m2'],9)
        self.assertEqual(s['implantacao']['faces_fechadas'],['fundo','esquerda'])
        self.assertEqual(s['quantitativos']['unidades_modeladas'],{'piso':1,'paredes':2,'balcao':1,'expositor':1})
        self.assertEqual(s['implantacao']['largura_reserva_m'],1.2)

    def test_5_by_6_corner(self):
        s=self.validate(generate(example(5,6,4,items=('piso','paredes','testeira','balcao','deposito','mesas','cadeiras','tv','led','expositor','jardim'))))
        self.assertEqual(s['quantitativos']['area_bruta_m2'],30)
        self.assertGreaterEqual(s['quantitativos']['componentes_geometricos'],16)
        self.assertIn('não executivo',memorial(s))

    def test_open_patterns(self):
        for n in (1,2,3,4):
            for ff in itertools.combinations(SIDES,n):
                with self.subTest(faces=ff):
                    s=self.validate(generate(example(faces=ff,items=('piso','paredes'))))
                    self.assertEqual([x['face'] for x in s['implantacao']['rotas']],list(ff))
                    self.assertEqual(len(s['implantacao']['faces_fechadas']),4-n)
                    self.assertEqual(s['quantitativos']['unidades_modeladas'].get('paredes',0),4-n)
    def test_island(self):
        s=self.validate(generate(example(5,4,3.4,faces=SIDES,items=('piso','balcao','mesas','tv'))))
        self.assertEqual(s['implantacao']['faces_fechadas'],[])
        self.assertFalse(s['implantacao']['nao_modelados'])

    def test_no_silent_failure(self):
        s=self.validate(generate(example(1.1,1.5,1.0,items=('piso','deposito','tv','copa','balcao'))))
        self.assertLess(s['implantacao']['largura_reserva_m'],1.2)
        self.assertEqual({x['item'] for x in s['implantacao']['nao_modelados']},{'copa','Depósito','TV','Balcão'})
        self.assertIn('copa',memorial(s))
    def test_quantities(self):
        s=self.validate(generate(example(5,6,3.5,items=('piso','Balcão','cadeiras'),quantidades={'Balcão':2,'cadeiras':4})))
        self.assertEqual(s['quantitativos']['unidades_modeladas']['balcao'],2)
        self.assertEqual(s['quantitativos']['cadeiras'],4)

    def test_bad_input(self):
        for changes in ({'area':500},{'largura':-1},{'altura':True},{'faces_abertas':[]},{'faces_abertas':['frente','frente']},{'cores':{'x':'white'}}):
            with self.subTest(changes=changes):
                with self.assertRaises(ValueError):
                    generate({**example(),**changes})


if __name__=='__main__':unittest.main()
