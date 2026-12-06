from fastapi.testclient import TestClient

from backend.src.api.main import app

client = TestClient(app)


class TestNationalRiskMap:
    def test_national_boundary_and_default_sri_lanka_viewport(self):
        import math
        r = client.get("/api/v1/gis/national-boundary")
        assert r.status_code == 200
        d = r.json()
        assert d["country"] == "Sri Lanka"
        assert d["crs"] == "EPSG:4326"
        assert d["is_watershed_boundary"] is False
        assert d["default_viewport"]["center"] == [7.87, 80.7]
        assert len(d["feature_collection"]["features"]) == 1

        # Verify chord-free topology: all rings closed and max segment < 0.25 deg
        geom = d["feature_collection"]["features"][0]["geometry"]
        assert geom["type"] == "MultiPolygon"
        assert len(geom["coordinates"]) == 391
        max_seg = 0.0
        for poly in geom["coordinates"]:
            for ring in poly:
                assert ring[0] == ring[-1]
                for i in range(len(ring) - 1):
                    seg = math.hypot(ring[i + 1][0] - ring[i][0], ring[i + 1][1] - ring[i][1])
                    if seg > max_seg:
                        max_seg = seg
        assert max_seg < 0.25

    def test_districts_endpoint_filtering_and_coverage_restrictions(self):
        r_all = client.get("/api/v1/gis/districts")
        assert r_all.status_code == 200
        d_all = r_all.json()
        assert d_all["total_districts"] == 25
        assert d_all["boundary_type"] == "administrative_boundary_not_watershed"

        by_name = {f["properties"]["adm2_name"]: f["properties"] for f in d_all["features"]}
        assert by_name["Ratnapura"]["research_area_status"] == "kalu_ganga_research_area"
        assert by_name["Ratnapura"]["has_local_dem_coverage"] is True
        assert by_name["Ratnapura"]["has_local_desinventar_coverage"] is True

        # Non-Kalu-Ganga districts must NOT claim Kalu Ganga DEM/CHIRPS/DesInventar coverage
        assert by_name["Kandy"]["research_area_status"] == "regional_exploratory_weather_only"
        assert by_name["Kandy"]["has_local_dem_coverage"] is False
        assert by_name["Kandy"]["has_local_chirps_coverage"] is False
        assert by_name["Kandy"]["has_local_desinventar_coverage"] is False

        # Backend district filter
        r_kandy = client.get("/api/v1/gis/districts?district=Kandy")
        assert r_kandy.status_code == 200
        assert r_kandy.json()["total_districts"] == 1
        assert r_kandy.json()["features"][0]["properties"]["adm2_name"] == "Kandy"

        r_bad = client.get("/api/v1/gis/districts?district=NonExistentDistrict")
        assert r_bad.status_code == 404

    def test_basins_endpoint_and_coverage_registry(self):
        r_bas = client.get("/api/v1/gis/basins")
        assert r_bas.status_code == 200
        bas = r_bas.json()
        assert bas["national_basins_available"] is False
        assert len(bas["basins"]) == 1
        assert bas["basins"][0]["basin_id"] == "kalu_ganga_candidate"
        assert bas["basins"][0]["is_official_watershed"] is False
        assert bas["basins"][0]["coverage_scope"] == "kalu_ganga_only"

        r_bad_bas = client.get("/api/v1/gis/basins?basin_id=mahaweli")
        assert r_bad_bas.status_code == 404

        r_reg = client.get("/api/v1/gis/coverage-registry")
        assert r_reg.status_code == 200
        scopes = {x["coverage_scope"] for x in r_reg.json()["datasets"]}
        assert {"national", "regional", "kalu_ganga_only", "partially_acquired", "unavailable"}.issubset(scopes)

    def test_outside_kalu_ganga_missing_terrain_and_missing_data_behaviour(self):
        # Missing rainfall returns Insufficient Data
        r_miss = client.post(
            "/api/v1/assessments/risk-map/point",
            json={"latitude": 7.2906, "longitude": 80.6336, "mode": "synthetic_test"},
        )
        assert r_miss.status_code == 200
        dm = r_miss.json()
        assert dm["location"]["assessment_scope"] == "regional_exploratory_outside_kalu_ganga"
        assert dm["terrain_context"]["dem_available"] is False
        assert dm["current_assessment"]["flood"]["risk_category"] == "Insufficient Data"
        assert dm["current_assessment"]["landslide"]["risk_category"] == "Insufficient Data"
