import unittest,base64,gzip
from datetime import datetime,timedelta
import numpy as np
from scripts.decision import decision, ORDER

class DecisionTests(unittest.TestCase):
    def test_ranking_uses_actual_road_mask_and_avoids_false_proximity(self):
        g={"nx":4,"ny":2,"dx":50,"x0":0,"y0":0,"origin":[3138000,1164000,5220],"inlets":[[25,25,5230,"A"]]}
        arrays={"main":np.array([[1,1,1,1],[0,0,0,0]],bool),"valid":np.ones((2,4),bool),
                "filled":np.array([[1,0,0,0],[0,0,0,0]],bool),"z":np.full((2,4),5230.)}
        runs={}
        for key,cap in zip(ORDER,[0,.5,2]):
            d=np.zeros((61,2,4),dtype='<u2')
            d[29:40,0,0]=int(700-cap*100)
            d[30:32,0,2]=350
            d[:,1,3]=9000 # nonroad must never be selected
            ts=[]
            for i in range(61):
                utc=(datetime.fromisoformat("2025-06-26T01:02:00+00:00")+timedelta(minutes=2*i)).isoformat().replace("+00:00","Z")
                x=d[i,0];ts.append({"utc":utc,"road_max_ft":float(x.max()/304.8),"road_area_over_1ft":float((x>=305).sum()*2500),"road_p95_ft":0.5})
            runs[key]={"grid_sha256":"grid","rain_sha256":"rain","solver_version":"v","shape":[61,2,4],"stats":ts,
                      "frames_b64":base64.b64encode(gzip.compress(d.tobytes())).decode(),"capacity_cfs_per_inlet":cap,"max_road_depth_ft":2.3,"runner":"Test"}
        out=decision(g,runs,arrays,"grid",lambda e,n:(-105+(e-3138000)/100000,39+(n-1164000)/100000))
        self.assertEqual(out["event_index"],29)
        self.assertEqual(len(out["shortlist"]["features"]),2)
        p=out["shortlist"]["features"][0]["properties"]
        self.assertEqual(p["local_x"],25)
        self.assertEqual(p["inferred_exposed_cells"],1)
        self.assertEqual(p["nearest_inlet_id"],"A")
        self.assertEqual(p["limited"]["threshold_sample_minutes"],22)
        self.assertEqual(p["limited"]["peak_area_ft2"],2500)
        self.assertEqual(out["scenarios"]["limited"]["threshold_samples"],11)
        self.assertLess(p["limited"]["peak_depth_ft"],3)
        runs["open"]["grid_sha256"]="stale"
        with self.assertRaises(ValueError): decision(g,runs,arrays,"grid")
