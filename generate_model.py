import torch
import torch.nn as nn
import torch.onnx

class BehavioralNet(nn.Module):
    def __init__(self):
        super(BehavioralNet, self).__init__()
        self.layer = nn.Linear(2, 2)
    def forward(self, x):
        return torch.softmax(self.layer(x), dim=1)

model = BehavioralNet()
dummy_input = torch.randn(1, 2)
torch.onnx.export(model, dummy_input, "behavior_model.onnx", 
                  input_names=['input'], output_names=['output'])
print("✅ behavior_model.onnx generated successfully!")