"""Enumerated string values used across the data model (BRIEF section 5)."""

from enum import Enum


class StoreCategory(str, Enum):
    bakery = "bakery"
    pastry = "pastry"
    restaurant = "restaurant"
    grocery = "grocery"
    hotel = "hotel"
    other = "other"


class OfferStatus(str, Enum):
    active = "active"
    cancelled = "cancelled"
    ended = "ended"


class ReservationStatus(str, Enum):
    reserved = "reserved"
    picked_up = "picked_up"
    cancelled_by_user = "cancelled_by_user"
    cancelled_by_partner = "cancelled_by_partner"
    no_show = "no_show"


class BlockSource(str, Enum):
    auto = "auto"
    admin = "admin"
