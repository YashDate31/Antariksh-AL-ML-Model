import torch
import torch.nn as nn

class SpatialTemporalAQINet(nn.Module):
    """
    CNN-LSTM Hybrid Architecture for AQI Prediction
    - CNN Extracts spatial features from Satellite images (AOD, HCHO, Fire)
    - LSTM Extracts temporal trends (weather patterns, daily accumulation)
    """
    def __init__(self, in_channels, seq_length, hidden_dim=128):
        super(SpatialTemporalAQINet, self).__init__()
        
        # Spatial Feature Extractor (CNN)
        self.cnn = nn.Sequential(
            nn.Conv2d(in_channels, 32, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.MaxPool2d(2),
            nn.Conv2d(32, 64, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.MaxPool2d(2),
            nn.Conv2d(64, 128, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.AdaptiveAvgPool2d((1, 1)) # Flattens spatial map into 128 features
        )
        
        # Temporal Feature Extractor (LSTM)
        self.lstm = nn.LSTM(input_size=128, hidden_size=hidden_dim, num_layers=2, batch_first=True)
        
        # Final Regressor to predict Surface AQI
        self.fc = nn.Sequential(
            nn.Linear(hidden_dim, 64),
            nn.ReLU(),
            nn.Dropout(0.3),
            nn.Linear(64, 1) # Predicts single continuous AQI value
        )

    def forward(self, x):
        # x shape: (batch_size, seq_length, in_channels, height, width)
        b, seq, c, h, w = x.size()
        
        # Reshape to process each timestep through the CNN independently
        x = x.view(b * seq, c, h, w)
        spatial_features = self.cnn(x)
        
        # Reshape back for LSTM: (batch_size, seq_length, features)
        spatial_features = spatial_features.view(b, seq, -1)
        
        # Pass through LSTM
        lstm_out, (hn, cn) = self.lstm(spatial_features)
        
        # Take the output of the last timestep to make prediction
        final_timestep = lstm_out[:, -1, :]
        
        # Predict AQI
        aqi_pred = self.fc(final_timestep)
        return aqi_pred

if __name__ == "__main__":
    # Test the architecture with dummy data
    print("Initializing CNN-LSTM Model...")
    
    batch_size = 4
    seq_length = 7 # 7 days of historical data
    channels = 4 # e.g. AOD, HCHO, Fire Mask, Temperature
    img_size = 64
    
    model = SpatialTemporalAQINet(in_channels=channels, seq_length=seq_length)
    
    # Dummy input: (Batch, Sequence, Channels, Height, Width)
    dummy_input = torch.randn(batch_size, seq_length, channels, img_size, img_size)
    
    output = model(dummy_input)
    print(f"Model Forward Pass Successful! Output shape: {output.shape}")
