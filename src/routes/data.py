from fastapi import FastAPI , APIRouter , Depends , UploadFile ,status , Request
from fastapi.responses import JSONResponse
from helpers.config import get_settings , Settings
from controllers import DataController , ProjectController,ProcessController
from .schema.data import ProcessRequest 
from models.ProjectModel import ProjectModel
from models.db_schemes import DataChunk , Asset
from models.AssetModel import AssetModel
from models.ChunkModel import ChunkModel
import os
import aiofiles
import logging
from models import ResponseSignal ,AssetTypeEnum

#load_dotenv(".env")
logger = logging.getLogger("uvicorn.error")

data_router = APIRouter(
    prefix="/api/v1/data",
    tags=["api_v1","data"],
)

@data_router.post("/upload/{project_id}")
async def upload_data(request:Request,project_id:str , file:UploadFile,
                      app_settings:Settings=Depends(get_settings)):
        
        project_model = await ProjectModel.create_instance(
             db_client=request.app.db_client
        )

        project =await project_model.get_project_or_create_one(
             project_id=project_id
        )
        # Validte the file proprities
        data_controller=DataController()
        is_valid , result_signal = data_controller.validate_uploaded_file(file=file)
        if not is_valid:
            return JSONResponse(
                    status_code = status.HTTP_400_BAD_REQUEST,
                    content= {
                          "signal":result_signal
                    }
            )
        project_dir_path = ProjectController().get_project_path(project_id=project_id)
        file_path ,asset_id = data_controller.generate_unique_filename(
             project_id=project_id,
             orig_file_name=file.filename
        )
        try:
            async with aiofiles.open(file_path, "wb") as f:
                while chunk := await file.read(app_settings.FILE_DEFAULT_CHUNK_SIZE):
                    await f.write(chunk)
        except Exception as e:

            logger.error(f"Error while uploading file: {e}")

            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={
                    "signal": ResponseSignal.FILE_UPLOAD_FAILED.value
                }
            )

        # store the assets in database
        asset_model = await AssetModel.create_instance(
             db_client=request.app.db_client
        )

        asset = Asset(
            asset_project_id=project.id,
            asset_type= AssetTypeEnum.FILE.value,
            asset_name = asset_id,
            asset_size = os.path.getsize(file_path),
        )

        asset_record = await asset_model.create_asset(
             asset=asset
        )

        
        return JSONResponse(
            content={
                "signal": ResponseSignal.FILE_UPLOAD_SUCCESS.value,
                "asset_id": str(asset_id),
            }
        )


@data_router.post("/process/{project_id}")
async def process(request:Request,project_id:str,process_request:ProcessRequest):
     # asset_id= ProcessRequest.asset_id
     chunk_size = process_request.chunk_size
     overlap_size=process_request.overlap_size
     do_reset = process_request.do_reset

     project_model = await ProjectModel.create_instance(
                    db_client=request.app.db_client
               )

     chunk_model = await ChunkModel.create_instance(
               db_client=request.app.db_client
          )
     
     project =await project_model.get_project_or_create_one(
                    project_id=project_id
               )


     process_controller = ProcessController(project_id=project_id)
     asset_model = await AssetModel.create_instance(
                    db_client=request.app.db_client 
                    )
     project_files_ids ={}
     if process_request.file_id:
          asset_record = await asset_model.get_asset_by_id(
                asset_project_id=project.id,
                asset_name=process_request.file_id,
          )
          if asset_record is None:
               return JSONResponse(
                    status_code = status.HTTP_400_BAD_REQUEST,
                    content={
                         "signal": ResponseSignal.FILE_NOT_FOUND.value
                    }
               )
          
          project_files_ids = {
            asset_record.id: asset_record.asset_name
        }
     else:
               

               project_files = await asset_model.get_all_project_assets(
                    asset_project_id=project.id,
                    asset_type=AssetTypeEnum.FILE.value
               )

               project_files_ids = {
                    file.id:file.asset_name
                    for file in project_files
               }

     if len(project_files_ids)==0:
               return JSONResponse(
               status_code = status.HTTP_400_BAD_REQUEST,
               content={
                    "signal": ResponseSignal.NO_FILES_TO_PROCESS.value
               }
          )


     no_records =0
     no_files=0
     if do_reset ==1:
          _=  await chunk_model.delete_chunks_by_project_id(
          project_id=project.id
          )

     for asset_id, file_id in project_files_ids.items():

          file_content = process_controller.get_file_content(file_id=file_id)

          # ممكن تتغير حب البزنيس
          if file_content is None or len(file_content)==0:
               logger.error(f"Error while processing file: {file_id} for project: {project_id}. File content is empty or could not be loaded.")
               continue

          file_chunks = process_controller.process_file_content(
                    file_content=file_content,
                    file_id=file_id,
                    chunk_size=chunk_size,
                   overlap_size=overlap_size,
                   
                   )

          if  file_chunks is None or len(file_chunks)==0:
               return JSONResponse(
                         status_code = status.HTTP_400_BAD_REQUEST,
                         content={
                              "signal": ResponseSignal.PROCESSING_FAILED.value
                         }
                    )
          
          file_chunks_records = [
                    DataChunk(
                         chunk_text= chunk.page_content,
                         chunk_metadata=chunk.metadata,
                         chunk_order=i+1,
                         chunk_project_id=project.id ,
                         chunk_asset_id=asset_id,
                         )
                         for i,chunk in enumerate(file_chunks)
                    ]   

          no_records += await chunk_model.insert_many_chunks(chunks=file_chunks_records)
          no_files +=1

     return JSONResponse(
                    content = {
                         "signal": ResponseSignal.PROCESSING_SUCCESS.value
                         ,"inserted_chunks": no_records
                    }
               )
               