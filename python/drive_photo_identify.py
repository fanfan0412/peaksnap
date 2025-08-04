# -*- coding: utf-8 -*-
from drive_photo_database import DrivePhotoDatabase
import random

class DrivePhotoIdentify:
    def __init__(self, drive):
        self.photo_database = DrivePhotoDatabase(drive)
        
    def identify_photo(self, photo_path):
        
        return {}