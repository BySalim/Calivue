import json

import numpy as np
import pandas as pd
import shapely
from fastapi import HTTPException
from shapely.geometry import shape
from sklearn.metrics.pairwise import haversine_distances
from sklearn.neighbors import BallTree

from . import analysis
from .config import DATA
from .model import predict
from .schemas import Profile, Selection

EARTH_RADIUS_KM = 6371
PRICE_CAP = 500001
LOCATION = ["latitude", "longitude"]


class Market:
    def __init__(self, districts):
        self.districts = districts
        self.coordinates = np.radians(districts[LOCATION].to_numpy())
        self.limits = {
            name: [float(districts[name].min()), float(districts[name].max())]
            for name in Profile.model_fields
        }
        names = json.loads((DATA / "cities.json").read_text(encoding="utf-8"))
        self.cities = pd.DataFrame(names, columns=["name", *LOCATION])
        self.city_tree = BallTree(np.radians(self.cities[LOCATION]), metric="haversine")
        nearest = self.city_tree.query(self.coordinates, return_distance=False).ravel()
        districts["city"] = self.cities.name.to_numpy()[nearest]
        districts["gap"] = districts.observed - districts.expected
        districts["gap_percent"] = (100 * districts.gap / districts.expected).round(1)
        districts["capped"] = districts.observed >= PRICE_CAP
        self.profiles = analysis.SimilarProfiles(districts)
        map_file = DATA / "california.json"
        self.land = shape(json.loads(map_file.read_text(encoding="utf-8"))["land"])
        shapely.prepare(self.land)

    def distances(self, latitude, longitude):
        point = np.radians([[latitude, longitude]])
        km = haversine_distances(point, self.coordinates)[0] * EARTH_RADIUS_KM
        return pd.Series(km, index=self.districts.index)

    def locate(self, latitude, longitude):
        distances = self.distances(latitude, longitude)
        return {"id": int(distances.idxmin()), "distance": round(distances.min(), 2)}

    def area(self, number, radius):
        if number not in self.districts.index:
            raise HTTPException(404, "District introuvable. Vérifiez son numéro.")
        center = self.districts.loc[number]
        distances = self.distances(center.latitude, center.longitude)
        area = self.districts.loc[distances <= radius].copy()
        area["distance"] = distances.round(2)
        return area

    def check_profile(self, profile):
        for name, value in profile.model_dump().items():
            minimum, maximum = self.limits[name]
            if not minimum <= value <= maximum:
                raise HTTPException(
                    422,
                    "Une valeur dépasse les limites observées en 1990. Vérifiez les caractéristiques du district.",
                )

    def new_location(self, location, radius):
        lat, lon = location.latitude, location.longitude
        distances = self.distances(lat, lon)
        if distances.min() > 0 and not shapely.contains_xy(self.land, lon, lat):
            raise HTTPException(
                422, "Choisissez un emplacement en Californie, sur la terre ferme."
            )
        index = self.city_tree.query(np.radians([[lat, lon]]), return_distance=False)[
            0, 0
        ]
        neighbors = self.districts.loc[distances <= radius]
        return {
            "district_id": None,
            "reference_id": int(distances.idxmin()),
            "reference_distance": round(distances.min(), 2),
            "city": self.cities.name.iloc[index],
            "latitude": lat,
            "longitude": lon,
            "observed": None,
            "capped": False,
            "expected": None,
            "gap": None,
            "gap_percent": None,
            "original": None,
        }, neighbors

    def estimate(self, selection: Selection, area=None):
        number = selection.district_id
        if selection.profile:
            self.check_profile(selection.profile)
        if selection.location:
            item, neighbors = self.new_location(selection.location, selection.radius)
            profile = selection.profile.model_dump()
            simulated = False
        else:
            if area is None:
                area = self.area(number, selection.radius)
            district = area.loc[number]
            original = Profile(
                **{name: district[name] for name in Profile.model_fields}
            )
            profile = (selection.profile or original).model_dump()
            simulated = profile != original.model_dump()
            neighbors = area.drop(number)
            item = {
                "district_id": number,
                "reference_id": number,
                "city": district.city,
                "latitude": district.latitude,
                "longitude": district.longitude,
                "observed": int(district.observed),
                "capped": bool(district.capped),
                "expected": int(district.expected),
                "gap": int(district.gap),
                "gap_percent": district.gap_percent,
                "original": original.model_dump(),
            }

        item["profile"] = profile
        price = item["expected"]
        if simulated or selection.location:
            inputs = pd.DataFrame([analysis.model_input(item)])
            price = int(predict(inputs, self.fold_for(item))[0])

        return {
            **item,
            "radius": selection.radius,
            "neighbors": len(neighbors),
            "average": round(neighbors.observed.mean()) if len(neighbors) else None,
            "reliability": analysis.local_errors(neighbors),
            "simulated": simulated,
            "prediction": price,
        }

    def fold_for(self, item):
        return int(self.districts.at[item["reference_id"], "fold"])

    def similar(self, selection):
        item = self.estimate(selection)
        distances = self.distances(item["latitude"], item["longitude"])
        results = []
        for number in self.profiles.find(item):
            match = self.estimate(
                Selection(district_id=number, radius=selection.radius)
            )
            results.append({"district": match, "distance": round(distances[number], 2)})
        return results

    def explore(self, number, radius):
        area = self.area(number, radius)
        summary = self.estimate(Selection(district_id=number, radius=radius), area)
        return {
            "center": summary,
            "districts": area.drop(columns="fold").reset_index().to_dict("records"),
            "limits": self.limits,
        }
