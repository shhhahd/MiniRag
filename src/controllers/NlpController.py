from .BaseController import BaseController
from models.db_schemes import Project , DataChunk , RetrievedDocument
from typing import List

from stores.llm.LLMEnums import DocumentTypeEnum
import json


class NLPController(BaseController):

    def __init__(self, vectordb_client,embedding_client,generation_client,template_parser):
        super().__init__()
        self.generation_client = generation_client
        self.embedding_client = embedding_client
        self.vectordb_client= vectordb_client
        self.template_parser=template_parser


    def create_collection_name(self,project_id:str):
        return f"collection_{project_id}".strip()

    def reset_vector_db_collection(self,project:Project):
        collection_name = self.create_collection_name(project_id=project.project_id)
        
        return self.vectordb_client.delete_collection(collection_name=collection_name)

    def get_vector_db_collection_info(self,project:Project):
        collection_name = self.create_collection_name(project_id=project.project_id)
        collection_info = self.vectordb_client.get_collection_info(collection_name=collection_name)

        return json.loads(
            json.dumps(collection_info, default=lambda x: x.__dict__)
        )
    

    def index_vector_db(self,chunks:List[DataChunk],chunks_ids:List[int],project:Project,do_reset:bool=False):

        # step1 :get collection name
        collection_name = self.create_collection_name(project_id=project.project_id)

        # step 2 : mange Items
        texts = [c.chunk_text for c in chunks]
        metadata = [c.chunk_metadata for c in chunks]

        vectors = [
            self.embedding_client.embed_text(text=text,document_type=DocumentTypeEnum.DOCUMENT.value)
            for text in texts
        ]

        # step 3 : create collection if not exist
        _ = self.vectordb_client.create_collection(
            collection_name=collection_name,
            do_reset=do_reset,
            embedding_size=self.embedding_client.embedding_size)

        # setep 4 : insert into vector db

        _ = self.vectordb_client.insert_many(
            collection_name= collection_name, texts= texts, 
            vectors = vectors, metadata = metadata, 
            record_ids=chunks_ids
            )


        return True


    def search_vector_db_collection_name(self,project:Project,text:str,limit:int=10):
        # 1 get collection name
        collection_name = self.create_collection_name(project_id=project.project_id)

        # 2 get text embedding
        vector = self.embedding_client.embed_text(
            text=text,
            document_type=DocumentTypeEnum.QUERY.value
        )
        if not vector or len(vector)==0:
            return False

        # 3 do semantic search
        results = self.vectordb_client.search_by_vector(
            collection_name=collection_name,
            vector=vector,
            limit=limit
        )

        if not results:
            return False

        return results

    def answer_rag_quetion(self,project:Project,query:str,limit:int=10):
        answer , full_prompt , chat_history= None,None,None
        # 1 retrived docs
        retrived_docs = self.search_vector_db_collection_name(
           project=project,
           text=query,
           limit=limit
       )
        if not retrived_docs or len(retrived_docs)==0:
            return answer , full_prompt , chat_history
        
        # 2 llm prompt
        system_prompt = self.template_parser.get(
            "rag","system_prompt"
        )
      
        document_prompt="\n".join([
            self.template_parser.get("rag","document_prompt",
               {"doc_num": idx+1,
                 "chunk_text": doc.text,
                })
            for idx,doc in enumerate(retrived_docs)
        ])
        footer_prompt=self.template_parser.get(
            "rag","footer_prompt",
            {"query":query}
        )
        chat_history=[
            self.generation_client.constract_prompt(
                prompt= system_prompt,
                role= self.generation_client.enums.SYSTEM.value,
            )
        ]
        full_prompt="\n\n".join({document_prompt,footer_prompt})

        answer = self.generation_client.generate_text(
            prompt = full_prompt,
            chat_history=chat_history
        )
        return answer , full_prompt , chat_history



        



    