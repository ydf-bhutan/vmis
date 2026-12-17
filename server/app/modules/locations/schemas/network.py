import uuid

from pydantic import BaseModel


class NetworkCounts(BaseModel):
    volunteers: int = 0
    male_volunteers: int = 0
    female_volunteers: int = 0
    organizations: int = 0
    schools: int = 0
    clusters: int = 0
    coordinators: int = 0
    events: int = 0


class DzongkhagNetwork(BaseModel):
    id: uuid.UUID
    name: str
    counts: NetworkCounts
    gewog_count: int
    chiwog_count: int
    thromde_count: int = 0
    demkhong_count: int = 0


class NetworkOverview(BaseModel):
    national: NetworkCounts
    dzongkhags: list[DzongkhagNetwork]


class ChiwogNetwork(BaseModel):
    id: uuid.UUID
    name: str
    volunteers: int


class GewogNetwork(BaseModel):
    id: uuid.UUID
    name: str
    volunteers: int
    chiwog_count: int
    chiwogs: list[ChiwogNetwork]


class DemkhongNetwork(BaseModel):
    id: uuid.UUID
    name: str
    volunteers: int


class ThromdeNetwork(BaseModel):
    id: uuid.UUID
    name: str
    volunteers: int
    demkhong_count: int
    demkhongs: list[DemkhongNetwork]


class DzongkhagNetworkDetail(DzongkhagNetwork):
    gewogs: list[GewogNetwork]
    thromdes: list[ThromdeNetwork] = []


class NetworkSnapshot(BaseModel):
    overview: NetworkOverview
    districts: dict[uuid.UUID, DzongkhagNetworkDetail]
