"""
训练数据准备脚本
将 sample_testcases.json 转换为微调所需的 Alpaca 格式

Alpaca 格式：
{
  "instruction": "请根据以下需求描述，生成测试用例",
  "input": "需求描述：用户登录功能...",
  "output": "生成的测试用例 JSON..."
}
"""

import json
import os
import random
from typing import List, Dict, Any


def load_sample_testcases(file_path: str) -> List[Dict[str, Any]]:
    """加载示例测试用例"""
    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)


def testcase_to_text(tc: Dict[str, Any]) -> str:
    """将测试用例对象转换为文本描述"""
    steps_text = "\n".join([f"  {i+1}. {step}" for i, step in enumerate(tc.get("steps", []))])
    return f"""
标题: {tc.get('title', '')}
模块: {tc.get('module', '')}
前置条件: {tc.get('preconditions', '')}
测试步骤:
{steps_text}
预期结果: {tc.get('expected', '')}
优先级: {tc.get('priority', '')}
类型: {tc.get('type', '')}
""".strip()


def generate_training_pairs(testcases: List[Dict[str, Any]]) -> List[Dict[str, str]]:
    """
    从测试用例生成训练数据对（Instruction-Input-Output）
    
    策略：
    1. 用部分用例作为"需求描述"，其余用例作为"生成的测试用例"
    2. 构造"根据需求生成用例"的训练样本
    3. 构造"评审测试用例"的训练样本
    """
    training_data = []
    
    # 策略1：根据需求描述生成测试用例
    # 将每个用例的 title + preconditions 作为需求描述，完整的用例作为输出
    for tc in testcases:
        instruction = "请根据以下需求信息，生成完整的测试用例。"
        input_text = f"需求模块：{tc.get('module', '')}\n需求描述：{tc.get('title', '')}\n前置条件：{tc.get('preconditions', '')}\n优先级要求：{tc.get('priority', 'P1')}"
        output_text = json.dumps(tc, ensure_ascii=False, indent=2)
        
        training_data.append({
            "instruction": instruction,
            "input": input_text,
            "output": output_text
        })
    
    # 策略2：根据模块名生成该模块的测试用例集合
    modules = {}
    for tc in testcases:
        module = tc.get("module", "未知模块")
        if module not in modules:
            modules[module] = []
        modules[module].append(tc)
    
    for module, module_testcases in modules.items():
        instruction = f"请为「{module}」模块生成完整的测试用例集。"
        input_text = f"模块名称：{module}\n请生成该模块的主要测试场景，包括正常流程、异常流程和边界条件。"
        output_text = json.dumps(module_testcases, ensure_ascii=False, indent=2)
        
        training_data.append({
            "instruction": instruction,
            "input": input_text,
            "output": output_text
        })
    
    # 策略3：测试用例评审（输入用例，输出评审意见）
    for tc in testcases:
        instruction = "请对以下测试用例进行评审，给出优化建议。"
        input_text = testcase_to_text(tc)
        output_text = f"""评审意见：
1. 覆盖率：该用例覆盖了{tc.get('type', '功能')}场景，建议补充其他类型场景
2. 清晰度：测试步骤清晰，可执行
3. 可验证性：预期结果明确
4. 建议：建议补充以下场景的测试用例：
   - 与该用例相关的边界值测试
   - 与该用例相关的异常流程测试
评分：85分"""
        
        training_data.append({
            "instruction": instruction,
            "input": input_text,
            "output": output_text
        })
    
    return training_data


def augment_data(training_data: List[Dict[str, str]], augment_factor: int = 2) -> List[Dict[str, str]]:
    """
    数据增强：通过改写 instruction 和 input 生成更多训练样本
    """
    augmented = []
    
    instruction_variants = [
        "请根据以下需求描述，生成测试用例。",
        "请根据需求信息，编写测试用例。",
        "请为以下需求生成结构化的测试用例。",
        "根据给出的需求，输出对应的测试用例。",
        "请基于以下需求描述，设计测试用例。",
    ]
    
    for item in training_data:
        # 原始样本
        augmented.append(item)
        
        # 增强样本
        for _ in range(augment_factor - 1):
            variant = item.copy()
            variant["instruction"] = random.choice(instruction_variants)
            augmented.append(variant)
    
    return augmented


def save_training_data(data: List[Dict[str, str]], output_path: str, format: str = "jsonl"):
    """
    保存训练数据
    format: "jsonl" 或 "json"
    """
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    if format == "jsonl":
        with open(output_path, "w", encoding="utf-8") as f:
            for item in data:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")
    else:
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    print(f"✅ 训练数据已保存到：{output_path}")
    print(f"   共 {len(data)} 条训练样本")


def main():
    # 路径配置
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sample_path = os.path.join(project_root, "data", "samples", "sample_testcases.json")
    output_jsonl = os.path.join(project_root, "data", "fine_tuning", "train.jsonl")
    output_json = os.path.join(project_root, "data", "fine_tuning", "train.json")
    
    print("=" * 60)
    print("训练数据准备工具")
    print("=" * 60)
    
    # 1. 加载示例数据
    print(f"\n[1/4] 加载示例测试用例：{sample_path}")
    testcases = load_sample_testcases(sample_path)
    print(f"   加载了 {len(testcases)} 条测试用例")
    
    # 2. 生成训练数据对
    print("\n[2/4] 生成训练数据对...")
    training_data = generate_training_pairs(testcases)
    print(f"   生成了 {len(training_data)} 条训练样本")
    
    # 3. 数据增强
    print("\n[3/4] 数据增强...")
    augmented_data = augment_data(training_data, augment_factor=2)
    print(f"   增强后共 {len(augmented_data)} 条训练样本")
    
    # 4. 保存
    print("\n[4/4] 保存训练数据...")
    save_training_data(augmented_data, output_jsonl, format="jsonl")
    save_training_data(augmented_data, output_json, format="json")
    
    print("\n" + "=" * 60)
    print("✅ 训练数据准备完成！")
    print("=" * 60)
    print(f"\n下一步：运行微调脚本")
    print(f"  python app/services/fine_tuning_service.py")


if __name__ == "__main__":
    main()
