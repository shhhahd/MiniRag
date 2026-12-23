from ..LLMInterface import LLMInterface
import cohere
from ..LLMEnums import CohereEnums ,DocumentTypeEnum
import logging

class CohrerProvider(LLMInterface):

    def __init__(self, api_key:str,
                 default_input_max_characters:int=1000,
                 default_output_max_tokens:int=1000,
                 tempreture:float=0.1):

        self.api_key = api_key
        self.default_input_max_characters=default_input_max_characters
        self.default_output_max_tokens=default_output_max_tokens
        self.tempreture=tempreture

        self.generation_model_id=None
        self.embedding_model_id=None
        self.embedding_size=None

        self.client = cohere.Client(api_key=self.api_key,)
        self.enums = CohereEnums

        self.logger = logging.getLogger(__name__)

    def set_generation_model(self,model_id:str):
        self.generation_model_id = model_id
    
        
    def set_embedding_model(self,model_id:str,embedding_size:int):
        self.embedding_model_id = model_id
        self.embedding_size=embedding_size
    
    
    def generate_text(self,prompt:str,chat_history:list=[],max_output_token:int=None,tempreture:float=None):
        if not self.client:
                     self.logger.error("Cohere client was not set")
                     return None
        
        if not self.generation_model_id:
                    self.logger.error("Cohere Generatin model was not set")
                    return None
        
        max_output_token = max_output_token if max_output_token else self.default_output_max_tokens
        tempreture = tempreture if tempreture else self.tempreture

        response = self.client.chat(
              model = self.generation_model_id,
              chat_history = chat_history,
              message =self.process_text(prompt),
              tempreture = tempreture,
              max_tokens=max_output_token
        )

        if not response or not response.text:
            self.logger.error("error in CoHere Generation")
            return None
        return response.text

        
    def embed_text(self,text:str,document_type:str=None):
        if not self.client:
             self.logger.error("Cohere client was not set")
             return None

        if not self.embedding_model_id:
            self.logger.error("Cohere Embedding model was not set")
            return None
        
        input_type = CohereEnums.DOCUMENT
        if document_type == DocumentTypeEnum.QUERY.value:
            input_type = CohereEnums.QUERY.value

        response = self.client.embed(
             model = self.embedding_model_id,
             texts = [self.process_text(text)],
             input_type = input_type,
             embedding_types = ["float"]
        )

        if not response or not response.embeddings or not response.embeddings.float:
            self.logger.error("Error while embedding text with CoHere")
            return None
        
        return response.embeddings.float[0]
    
    
        
    def constract_prompt(self,prompt:str,role:str):
        return {
              "role":role,
              "text":self.process_text(prompt)
        }
    

    def process_text(self,text):
         return text[:self.default_input_max_characters].strip()
    