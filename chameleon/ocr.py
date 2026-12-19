"""Donut CORD-v2 document parsing on CPU. Output is an untrusted draft, never auto-ingested."""
from io import BytesIO
from pathlib import Path
import re
import os
from .domain import digest

MAX_BYTES=8*1024*1024
def open_page(name,data,page=1):
    from PIL import Image,ImageOps
    if not data or len(data)>MAX_BYTES:raise ValueError("File empty or exceeds 8 MiB")
    suffix=Path(name).suffix.lower()
    if suffix==".pdf":
        if not data.startswith(b"%PDF"):raise ValueError("Invalid PDF")
        import fitz
        with fitz.open(stream=data,filetype="pdf") as doc:
            if doc.needs_pass:raise ValueError("Encrypted PDF not supported")
            if len(doc)>12 or not 1<=page<=len(doc):raise ValueError("PDF must be <=12 pages; select a valid page")
            p=doc[page-1];rect=p.rect
            scale=min(2.0,1800/max(rect.width,rect.height,1))
            pix=p.get_pixmap(matrix=fitz.Matrix(scale,scale),alpha=False,colorspace=fitz.csRGB)
            image=Image.frombytes("RGB",[pix.width,pix.height],pix.samples)
    elif suffix in (".png",".jpg",".jpeg"):
        if page!=1:raise ValueError("Image source has exactly one page")
        with Image.open(BytesIO(data)) as im:
            if im.width*im.height>20_000_000:raise ValueError("Image too large")
            image=ImageOps.exif_transpose(im).convert("RGB")
    else:raise ValueError("Only PDF, PNG and JPEG are accepted")
    image.thumbnail((1800,1800))
    return image

class DonutOCR:
    def __init__(self,s):
        os.environ["HF_HUB_OFFLINE"]="1";os.environ["TRANSFORMERS_OFFLINE"]="1"
        import torch
        from transformers import DonutProcessor,VisionEncoderDecoderModel
        path=s.model_root/"donut"
        if not path.is_dir():raise RuntimeError("Local Donut model missing; run tools/prepare_models.py")
        torch.set_num_threads(s.threads)
        self.processor=DonutProcessor.from_pretrained(str(path),local_files_only=True)
        self.model=VisionEncoderDecoderModel.from_pretrained(str(path),local_files_only=True).to("cpu").eval()
        self.torch=torch
    def extract(self,image):
        tokenizer=self.processor.tokenizer
        ids=tokenizer("<s_cord-v2>",add_special_tokens=False,return_tensors="pt").input_ids
        pixels=self.processor(image,return_tensors="pt").pixel_values
        options={"max_length":min(768,self.model.decoder.config.max_position_embeddings),
                 "pad_token_id":tokenizer.pad_token_id,"eos_token_id":tokenizer.eos_token_id,
                 "use_cache":True,"num_beams":1,"return_dict_in_generate":True}
        if tokenizer.unk_token_id is not None:options["bad_words_ids"]=[[tokenizer.unk_token_id]]
        with self.torch.inference_mode():
            output=self.model.generate(pixel_values=pixels,decoder_input_ids=ids,**options)
        sequence=self.processor.batch_decode(output.sequences)[0]
        for token in (tokenizer.eos_token,tokenizer.pad_token):
            if token:sequence=sequence.replace(token,"")
        sequence=re.sub(r"^<s_cord-v2>","",sequence.strip(),count=1)
        obj=self.processor.token2json(sequence)
        if not isinstance(obj,dict):raise ValueError("Donut did not return structured fields")
        return obj

def suggestions(obj):
    """Preserve extracted amounts as raw text: separators and currency need human review."""
    menu=obj.get("menu",[])
    if isinstance(menu,dict):menu=[menu]
    lines=[]
    if isinstance(menu,list):
        for x in menu[:25]:
            if not isinstance(x,dict):continue
            lines.append({"description":str(x.get("nm",""))[:120],"quantity_raw":str(x.get("cnt",""))[:50],
                          "unit_price_raw":str(x.get("unitprice",""))[:50],"line_price_raw":str(x.get("price",""))[:50]})
    total=obj.get("total",{})
    return {"lines":lines,"total_raw":str(total.get("total_price",""))[:80] if isinstance(total,dict) else "",
            "note":"CORD receipt fields are draft suggestions only. Verify supplier, invoice number, dates, currency, line prices and total manually."}
