"""Fine-tuning LoRA de Qwen; seules les couches LoRA sont entraînées."""
import json
import torch
from transformers import AutoTokenizer, AutoModelForCausalLM, Trainer, TrainingArguments
from peft import LoraConfig, get_peft_model
from agent import BASE_MODEL, ROOT, messages, diagnose
from train_baseline import read_rows

def train():
    if not torch.cuda.is_available():
        raise RuntimeError("Activez un GPU dans Colab (Runtime > Change runtime type > T4 GPU).")
    tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL)
    model = AutoModelForCausalLM.from_pretrained(BASE_MODEL)
    model = get_peft_model(model, LoraConfig(
        r=8, lora_alpha=16, target_modules=["q_proj", "v_proj"],
        lora_dropout=0.05, task_type="CAUSAL_LM"))
    model.print_trainable_parameters()
    samples = []
    for row in read_rows("train"):
        prompt = messages(row["log"], row["step"])
        answer = json.dumps({k: row[k] for k in ("category", "cause", "solution", "action")}, ensure_ascii=False)
        before = tokenizer.apply_chat_template(prompt, tokenize=True, add_generation_prompt=True)
        full = tokenizer.apply_chat_template(prompt + [{"role": "assistant", "content": answer}], tokenize=True)
        assert full[:len(before)] == before, "Chat template mismatch"
        samples.append({"input_ids": full, "labels": [-100] * len(before) + full[len(before):]})

    # On masque le prompt et le padding dans la loss : le modèle apprend la réponse.
    def collate(batch):
        length = max(len(row["input_ids"]) for row in batch)
        ids, labels, masks = [], [], []
        for row in batch:
            n = length - len(row["input_ids"])
            ids.append(row["input_ids"] + [tokenizer.pad_token_id] * n)
            labels.append(row["labels"] + [-100] * n)
            masks.append([1] * len(row["input_ids"]) + [0] * n)
        return {"input_ids": torch.tensor(ids), "labels": torch.tensor(labels), "attention_mask": torch.tensor(masks)}

    args = TrainingArguments(
        output_dir=str(ROOT / "training_output"),
        num_train_epochs=4, per_device_train_batch_size=4,
        gradient_accumulation_steps=2, learning_rate=0.0003,
        fp16=True, logging_steps=5, save_strategy="no",
        report_to="none", seed=42)
    trainer = Trainer(model=model, args=args, train_dataset=samples, data_collator=collate)
    trainer.train()
    adapter = ROOT / "model/qwen-lora"
    model.save_pretrained(adapter)
    tokenizer.save_pretrained(adapter)
    print("Adaptateur sauvegardé :", adapter)

    # Évaluation sur 36 logs synthétiques jamais utilisés pendant l'entraînement.
    model.eval()
    examples = []
    for row in read_rows("test"):
        prediction = diagnose(row["log"], row["step"], (tokenizer, model))
        examples.append({"log":row["log"], "expected":row["category"],
                         "predicted":prediction["category"], "expected_action":row["action"],
                         "predicted_action":prediction["action"]})
    report = {"total":len(examples),
              "category_correct":sum(e["expected"] == e["predicted"] for e in examples),
              "action_correct":sum(e["expected_action"] == e["predicted_action"] for e in examples),
              "examples":examples}
    (adapter / "evaluation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print({k:v for k,v in report.items() if k != "examples"})

if __name__ == "__main__":
    train()
