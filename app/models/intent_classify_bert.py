from torch import nn
from transformers import AutoModel
from configs import config
class IntentClassifyBert(nn.Module):
    def __init__(self, labels):
        super().__init__()
        self.labels = labels
        self.bert = AutoModel.from_pretrained(config.PRE_TRAINED_DIR / 'bertbase-chinese')
        self.linear = nn.Linear(self.bert.config.hidden_size, len(labels))
        self.loss_func = nn.CrossEntropyLoss()
    def forward(self, input_ids, attention_mask, labels=None):
        outputs = self.bert(input_ids=input_ids, attention_mask=attention_mask)
        cls_hidden_state = outputs.last_hidden_state[:, 0, :]
        logits = self.linear(cls_hidden_state)
        # logits.shape = [batch_size, num_labels]
        predictions = logits.argmax(dim=-1)
        # predictions = [batch_size]
        result = {"predictions": predictions}
        if labels is not None:
            loss = self.loss_func(logits, labels)
            result['loss'] = loss
        return result

    
from datasets import load_dataset , ClassLabel
from transformers import AutoTokenize r

import sys
from pathlib import Path
# 将项目根目录加入sys .path


PROJECT_ROOT = Path ( file  ).resolve ().parent .parent .parent
if str(PROJECT_ROOT) not in sys .path :
    sys .path .insert(0 , str(PROJECT_ROOT))
     sys .path .insert(0 , str(PROJECT_ROOT / "src "))

from configs import config

def process_data():
     # 读取数据
    dataset = load_dataset("csv ", data_files=str(config .DATA_DIR /'intent_classify ' / 'raw ' / 'data .csv '))["train"]

     # 清洗标签：去除前后空格（避免"abc " 和"abc " 被视为不同标签）
    dataset = dataset.map(lambda ex: {"intent": ex["intent"].strip()})

    # 获取唯一标签并排序（保证映射顺序稳定）
    all_labels = sorted (dataset .unique("intent"))

    # 创建标签到ID的映射
    label2id = {label : idx for idx , label in enumerate(all_labels)}

    # 手动将字符串标签转换为整数ID
    dataset = dataset.map(lambda ex: {"intent": label2id[ex["intent"]]})

    dataset = dataset .cast_column ('intent ', ClassLabel (names=all_labels))
    print(all_labels)

dataset_dict = dataset .train_test_split(train_size=0 .8 , stratify_by_column='intent ')
dataset_dict ['valid '], dataset_dict ['test '] =dataset_dict ['test '].train_test_split(test_size=0 .5 , stratify_by_column='intent ').values ()

# 编码器数据
tokenize r = AutoTokenize r .from_pretrained (config .PRE_TRAINED_DIR / 'bertbase-chinese ')

def map_func (batch):
    inputs = tokenize r(batch ['text '], truncation=True , padding='max_length ', max_length=32)
    input_ids = inputs ['input_ids ']
    attention_mask = inputs ['attention_mask ']
    return {
        'input_ids ': input_ids ,
        'attention_mask ': attention_mask ,
        'labels ': batch ['intent ']
    }

dataset_dict = dataset_dict.map(map_func, batched=True, remove_columns=['text ', 'intent '])
dataset_dict.save_to_disk(config.DATA_DIR / 'intent_classify' / 'processed')

if  name   == ' main  ':
    process_data()


from pathlib import Path

from datasets import load_from_disk
import sys
from pathlib import Path
# 将项目根目录加入sys .path
PROJECT_ROOT = Path ( file  ).resolve ().parent .parent .parent
sys .path .insert(0 , str(PROJECT_ROOT))
sys .path .insert(0 , str(PROJECT_ROOT / "src "))

from configs import config
from models .intent_classify_bert import IntentClassifyBert
from runner .Trainer import Trainer , TrainingConfig
if  name   == ' main  ':
    model = IntentClassifyBert(config .INTENT_LIST)
    dataset_dict = load_from_disk (config .DATA_DIR / 'intent_classify ' /'processed ')
    train_dataset = dataset_dict ['train ']
    valid_dataset = dataset_dict ['valid ']
    test_dataset = dataset_dict ['test ']
  
    training_config = TrainingConfig (
        lr=5e-6 ,
        early_stop_metric='accuracy ',
        early_stop_patience=5 ,
        logs_dir=Path ('/root/tf-logs/intent_classify_bert '),
        output_dir=config .CHECKPOINT_DIR / 'intent_classify ',
        train_batch_size=4 ,
        valid_batch_size=4 ,
        enable_amp=True ,
        eval_steps=100 ,
        save_steps=100 ,
        log_steps=20
    )

    def compute_metrics(predictions , labels):
        total_count = 0
        correct_count = 0
        for pred , label in zip(predictions , labels):
            if p red == label :
                correct_count += 1
            total_count += 1
        return {'accuracy ': correct_count / total_count}


    trainer = Trainer(model , train_dataset , test_dataset , valid_dataset , training_config , compute_metrics)
    trainer .train()

class BasePredictor :
    def  init  (self , model , tokenize r , device):
        self .device = device
        self.model = model.to(self.device)
        self .tokenize r = tokenize r

    def predict(self , inputs : list [str] | str):
        pass

class IntentClassifyBertPredictor(BasePredictor):
    def predict(self , inputs : list [str] | str , batch_size=16):
        is_str = isinstance(inputs , str)
        if is_str :
            inputs = [inputs]
        encoded = self .tokenize r(inputs , padding=True , return_tensors='pt ')
        input_ids = encoded ['input_ids '].to(self .device)
        attention_mask = encoded ['attention_mask '].to(self .device)
        predictions = []
        for i in range(0 , input_ids .shape [0], batch_size):
            batch_input_ids = input_ids [i :i + batch_size]
            batch_attention_mask = attention_mask [i :i + batch_size]
            batch_outputs = self .model (batch_input_ids , batch_attention_mask)
            batch_predictions = batch_outputs ['predictions ']
            predictions .extend (batch_predictions)
        result = [self .model .labels [prediction] for prediction in predictions]
        if is_str :
            return result [0]
        return result

    # 测试IntentClassifyBert
    model = IntentClassifyBert(labels=config .INTENT_LIST)
    model .load_state_dict(torch .load (config .CHECKPOINT_DIR / 'intent_classify ' /'best.pt ',map_location=torch.device('cpu')))
    tokenize r = AutoTokenize r .from_pretrained (config .PRE_TRAINED_DIR / 'bert-basechinese ')
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    predictor = IntentClassifyBertPredictor(model , tokenize r , device)
    print(predictor .predict('小米12S Ultra都有哪些版本？')) #查询某商品的所有单品