"""
基于 Unsloth 的 LoRA 微调服务
支持对 Qwen2.5 / Llama3 等模型进行轻量级微调
使其更擅长生成测试用例
"""

import os
import json
import logging
from typing import Optional, Dict, Any, List
from pathlib import Path

from config.settings import settings

logger = logging.getLogger(__name__)

# 检查 unsloth 是否可用
UNSLOTH_AVAILABLE = False
try:
    from unsloth import FastLanguageModel
    from transformers import TrainingArguments
    from trl import SFTTrainer
    import torch
    UNSLOTH_AVAILABLE = True
    logger.info("✅ unsloth 已安装，微调功能可用")
except ImportError:
    logger.warning("⚠️ unsloth 未安装，微调功能不可用")
    logger.warning("   安装命令：pip install unsloth")


class FineTuningService:
    """微调服务 - 使用 Unsloth + LoRA"""
    
    def __init__(
        self,
        base_model: str = "qwen2.5:7b",  # Ollama 中的基础模型名
        data_path: str = "data/fine_tuning/train.jsonl",
        output_dir: str = "models/fine_tuned",
    ):
        self.base_model = base_model
        self.data_path = data_path
        self.output_dir = output_dir
        self.trainer = None
        self.model = None
        self.tokenizer = None
        
    def prepare_data(self) -> List[Dict]:
        """
        准备训练数据（从 JSONL 文件加载）
        """
        data = []
        with open(self.data_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    data.append(json.loads(line))
        logger.info(f"加载了 {len(data)} 条训练数据")
        return data
    
    def format_for_alpaca(self, examples: List[Dict]) -> Dict[str, List[str]]:
        """
        将训练数据格式化为 Alpaca 格式（用于 SFTTrainer）
        """
        formatted = {"text": []}
        
        for example in examples:
            instruction = example.get("instruction", "")
            input_text = example.get("input", "")
            output = example.get("output", "")
            
            # Alpaca 格式模板
            if input_text:
                text = f"""Below is an instruction that describes a task, paired with an input that provides further context. Write a response that appropriately completes the request.

### Instruction:
{instruction}

### Input:
{input_text}

### Response:
{output}"""
            else:
                text = f"""Below is an instruction that describes a task. Write a response that appropriately completes the request.

### Instruction:
{instruction}

### Response:
{output}"""
            
            formatted["text"].append(text)
        
        return formatted
    
    def train(
        self,
        model_name: str = "unsloth/Qwen2.5-7B-Instruct-bnb-4bit",  # HuggingFace 模型名
        max_seq_length: int = 2048,
        lora_r: int = 16,
        lora_alpha: int = 16,
        lora_dropout: float = 0.0,
        batch_size: int = 2,
        gradient_accumulation_steps: int = 4,
        num_train_epochs: int = 3,
        learning_rate: float = 2e-4,
        save_steps: int = 100,
        output_dir: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        执行 LoRA 微调
        
        Args:
            model_name: HuggingFace 模型名（需与 Ollama 中的模型对应）
            max_seq_length: 最大序列长度
            lora_r: LoRA rank（越大参数越多，推荐 8-32）
            lora_alpha: LoRA alpha
            lora_dropout: LoRA dropout
            batch_size: 训练批次大小
            gradient_accumulation_steps: 梯度累积步数
            num_train_epochs: 训练轮数
            learning_rate: 学习率
            save_steps: 保存步数
            output_dir: 输出目录
        
        Returns:
            训练结果字典
        """
        if not UNSLOTH_AVAILABLE:
            raise RuntimeError(
                "unsolth 未安装！\n"
                "安装命令：pip install unsloth\n"
                "或访问：https://github.com/unslothai/unsloth"
            )
        
        output_dir = output_dir or self.output_dir
        os.makedirs(output_dir, exist_ok=True)
        
        logger.info("=" * 60)
        logger.info("开始微调")
        logger.info(f"  模型：{model_name}")
        logger.info(f"  数据：{self.data_path}")
        logger.info(f"  输出：{output_dir}")
        logger.info("=" * 60)
        
        # 1. 加载模型（4-bit 量化，节省显存）
        logger.info("[1/5] 加载基础模型...")
        self.model, self.tokenizer = FastLanguageModel.from_pretrained(
            model_name=model_name,
            max_seq_length=max_seq_length,
            dtype=None,  # 自动选择
            load_in_4bit=True,  # 4-bit 量化
        )
        
        # 2. 添加 LoRA 适配器
        logger.info("[2/5] 添加 LoRA 适配器...")
        self.model = FastLanguageModel.get_peft_model(
            self.model,
            r=lora_r,
            lora_alpha=lora_alpha,
            lora_dropout=lora_dropout,
            target_modules=["q_proj", "k_proj", "v_proj", "o_proj"],
            bias="none",
            use_gradient_checkpointing="unsloth",  # 节省显存
        )
        
        # 3. 加载训练数据
        logger.info("[3/5] 加载训练数据...")
        train_data = self.prepare_data()
        formatted_data = self.format_for_alpaca(train_data)
        
        # 4. 配置训练参数
        logger.info("[4/5] 配置训练参数...")
        training_args = TrainingArguments(
            output_dir=output_dir,
            per_device_train_batch_size=batch_size,
            gradient_accumulation_steps=gradient_accumulation_steps,
            num_train_epochs=num_train_epochs,
            learning_rate=learning_rate,
            fp16=not torch.cuda.is_bf16_supported(),
            bf16=torch.cuda.is_bf16_supported(),
            logging_steps=10,
            save_steps=save_steps,
            save_total_limit=3,
            remove_unused_columns=False,
            report_to="none",  # 不使用 wandb
        )
        
        # 5. 创建 Trainer 并开始训练
        logger.info("[5/5] 开始训练...")
        trainer = SFTTrainer(
            model=self.model,
            tokenizer=self.tokenizer,
            train_dataset=formatted_data,
            dataset_text_field="text",
            max_seq_length=max_seq_length,
            args=training_args,
        )
        
        trainer.train()
        
        # 6. 保存模型
        logger.info("保存微调后的模型...")
        self.model.save_pretrained(os.path.join(output_dir, "lora"))
        self.tokenizer.save_pretrained(os.path.join(output_dir, "lora"))
        
        # 7. 保存为 GGUF 格式（可用于 Ollama）
        logger.info("导出为 GGUF 格式（用于 Ollama 部署）...")
        self.model.save_pretrained_gguf(
            os.path.join(output_dir, "gguf"),
            self.tokenizer,
        )
        
        logger.info("=" * 60)
        logger.info("✅ 微调完成！")
        logger.info(f"   LoRA 权重：{output_dir}/lora")
        logger.info(f"   GGUF 格式：{output_dir}/gguf")
        logger.info("=" * 60)
        
        return {
            "status": "success",
            "output_dir": output_dir,
            "lora_path": os.path.join(output_dir, "lora"),
            "gguf_path": os.path.join(output_dir, "gguf"),
        }
    
    def export_to_ollama(
        self,
        gguf_path: str,
        model_name: str = "testcase-qwen",
        template: str = "qwen",
    ) -> str:
        """
        将微调后的模型导出为 Ollama 格式
        
        Args:
            gguf_path: GGUF 模型文件路径
            model_name: Ollama 中的模型名
            template: 对话模板（qwen/llama/chatml）
        
        Returns:
            Modelfile 路径
        """
        modelfile_path = os.path.join(self.output_dir, "Modelfile")
        
        modelfile_content = f"""FROM {gguf_path}

# 设置对话模板
TEMPLATE """{template}"""

# 系统提示词
SYSTEM """你是一个专业的软件测试工程师，擅长编写高质量的测试用例。"""

# 模型参数
PARAMETER temperature 0.1
PARAMETER top_p 0.9
PARAMETER repeat_penalty 1.1
"""
        
        with open(modelfile_path, "w", encoding="utf-8") as f:
            f.write(modelfile_content)
        
        logger.info(f"✅ Modelfile 已生成：{modelfile_path}")
        logger.info(f"   运行以下命令导入 Ollama：")
        logger.info(f"   ollama create {model_name} -f {modelfile_path}")
        
        return modelfile_path


def create_fine_tuning_config(output_path: str = "config/fine_tuning.yaml"):
    """
    创建微调配置文件
    """
    config_content = f"""# 微调配置文件
# 使用：python -m app.services.fine_tuning_service --config {output_path}

# ==================== 模型配置 ====================
model:
  # HuggingFace 模型名（需与 Ollama 中使用的模型对应）
  # Qwen2.5: unsloth/Qwen2.5-7B-Instruct-bnb-4bit
  # Llama3.1: unsloth/Llama-3.1-8B-Instruct-bnb-4bit
  huggingface_name: "unsloth/Qwen2.5-7B-Instruct-bnb-4bit"
  
  # Ollama 中的模型名（用于导出后加载）
  ollama_name: "testcase-qwen"
  
  # 最大序列长度
  max_seq_length: 2048

# ==================== LoRA 配置 ====================
lora:
  r: 16                    # LoRA rank（8-32，越大效果越好但参数越多）
  alpha: 16                # LoRA alpha
  dropout: 0.0             # Dropout
  target_modules:           # 目标模块
    - "q_proj"
    - "k_proj"
    - "v_proj"
    - "o_proj"

# ==================== 训练配置 ====================
training:
  batch_size: 2            # 批次大小（根据显存调整）
  gradient_accumulation: 4  # 梯度累积
  num_epochs: 3             # 训练轮数
  learning_rate: 2.0e-4    # 学习率
  save_steps: 100           # 保存步数

# ==================== 数据配置 ====================
data:
  train_file: "data/fine_tuning/train.jsonl"
  validation_split: 0.1     # 验证集比例
  
# ==================== 输出配置 ====================
output:
  dir: "models/fine_tuned"
  save_gguf: true           # 是否导出为 GGUF（用于 Ollama）
  push_to_ollama: true      # 是否自动导入到 Ollama
"""
    
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(config_content)
    
    print(f"✅ 配置文件已创建：{output_path}")
    return output_path


if __name__ == "__main__":
    # 简单测试
    service = FineTuningService()
    
    # 1. 准备数据
    print("准备训练数据...")
    service.data_path = "data/fine_tuning/train.jsonl"
    
    # 2. 开始训练（需要先准备数据和安装 unsloth）
    print("\n请先运行：python data/fine_tuning/prepare_data.py")
    print("然后运行微调：python -m app.services.fine_tuning_service")
    print("\n或者直接使用脚本：")
    print("  python app/services/fine_tuning_service.py --model unsloth/Qwen2.5-7B-Instruct-bnb-4bit")
