from .BaseDataModel import BaseDataModel
from .db_schemes import Asset
from .enums.DataBaseEnums import DataBaseEunm
from bson import ObjectId


class AssetModel(BaseDataModel):
    def __init__(self, db_client:object):
            super().__init__(db_client=db_client)
            self.collection = self.db_client[DataBaseEunm.COLLECTION_ASSET_NAME.value]
    
    @classmethod
    async def create_instance(cls,db_client:object):
            instance = cls(db_client)
            await instance.init_collection()
            return instance
    
        
    async def init_collection(self):
            all_collections = await self.db_client.list_collection_names() 
            if DataBaseEunm.COLLECTION_ASSET_NAME.value not in all_collections:
                self.collection = self.db_client[DataBaseEunm.COLLECTION_ASSET_NAME.value]
                indexes = Asset.get_indexes()
                for ind in indexes:
                    await self.collection.create_index(
                        ind["keys"],
                        name=ind["name"],
                        unique=ind["unique"]
                    )

    async def create_asset(self, asset:Asset):
            result = await self.collection.insert_one(
                asset.dict(by_alias=True, exclude_unset=True))
            asset.id = result.inserted_id
            return asset

    async def get_all_project_assets(self,asset_project_id:str,asset_type:str):
        result = await self.collection.find({
            "asset_project_id":ObjectId(asset_project_id) if isinstance(asset_project_id,str) else asset_project_id,
            "asset_type": asset_type
        }).to_list(length=None)

        if result is None:
            return []

        return [
              Asset(**doc) 
              for doc in result
              ]

    async def get_asset_by_id(self,asset_project_id:str,asset_name:str):
          rec = await self.collection.find_one({
                "asset_project_id":ObjectId(asset_project_id) if isinstance(asset_project_id,str) else asset_project_id,
                "asset_name": asset_name
          })

          if rec:
                return Asset(**rec)

          return None