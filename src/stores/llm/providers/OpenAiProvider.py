from ..LLMInterface import LLMInterface
from openai import OpenAI
from ..LLMEnums import OpenAIEnums
import logging

class OpenAiProvider(LLMInterface):

    def __init__(self, api_key:str,api_url:str=None,
                 default_input_max_characters:int=1000,
                 default_output_max_tokens:int=1000,
                 tempreture:float=0.1):

        self.api_key = api_key
        self.api_url=api_url
        self.default_input_max_characters=default_input_max_characters
        self.default_output_max_tokens=default_output_max_tokens
        self.tempreture=tempreture

        self.generation_model_id=None
        self.embedding_model_id=None
        self.embedding_size=None

        self.client = OpenAI(
            api_key=self.api_key,
            base_url=self.api_url if self.api_url and len(self.api_url) else None
        )
        self.enums= OpenAIEnums

        self.logger = logging.getLogger(__name__)

    def set_generation_model(self,model_id:str):
        self.generation_model_id = model_id
    
        
    def set_embedding_model(self,model_id:str,embedding_size:int):
        self.embedding_model_id = model_id
        self.embedding_size=embedding_size
    
    
    def generate_text(self,prompt:str,chat_history:list=[],max_output_token:int=None,tempreture:float=None):
        if not self.client:
                     self.logger.error("OpenAi client was not set")
                     return None
        
        if not self.generation_model_id:
                    self.logger.error("OpenAi Generatin model was not set")
                    return None

        
        max_output_token = max_output_token if max_output_token else self.default_output_max_tokens
        tempreture = tempreture if tempreture else self.tempreture

        chat_history.append(
              self.constract_prompt(prompt=prompt , role=OpenAIEnums.USER.value)
        )

        response =self.client.chat.completions.create(
           model = self.generation_model_id,
           messages = chat_history,
           max_tokens = max_output_token,
           temperature = tempreture  
        )

        if not response or not response.choices or len(response.choices) == 0 or not response.choices[0].message:
            self.logger.error("Error while generating text with OpenAI")
            return None 

        return response.choices[0].message.content
        
    def embed_text(self,text:str,document_type:str=None):
        if not self.client:
             self.logger.error("OpenAi client was not set")
             return None

        if not self.embedding_model_id:
            self.logger.error("OpenAi Embedding model was not set")
            return None

        response = self.client.embeddings.create(
             text,
             self.embedding_model_id
        )

        if not response or not response.data or len(response.data)==0 or not response.data[0].embedding:
             self.logger.error("OpenAi Error in Embedding")
             return None

        return response.data[0].embedding
    
    
        
    def constract_prompt(self,prompt:str,role:str):
        return {
              "role":role,
              "content":self.process_text(prompt)
        }
    

    def process_text(self,text):
         return text[:self.default_input_max_characters].strip()
    