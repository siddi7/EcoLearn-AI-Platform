# EcoLearn AI Platform

An intelligent, adaptive environmental education platform that combines gamification, artificial intelligence, and real-world impact measurement to create engaging and effective environmental learning experiences.

## Features

- **AI-Powered Learning**: Multi-Agent Reinforcement Learning system for personalized education
- **Gamification**: Earn EcoCoins, unlock achievements, and compete on leaderboards
- **Real-World Impact**: Verify environmental actions using computer vision and IoT
- **Multilingual Support**: Content available in multiple Indian languages
- **Adaptive Curriculum**: Personalized learning paths based on student progress
- **Blockchain Verification**: Immutable records of environmental achievements
- **Comprehensive Analytics**: Track learning outcomes and environmental impact

## Project Structure

```
.
├── backend/                  # Backend services
│   ├── ai-service/          # AI/ML models and services
│   ├── api-gateway/         # Kong API Gateway configuration
│   ├── auth-service/        # Authentication and user management
│   ├── blockchain-service/  # Smart contracts and blockchain integration
│   ├── content-service/     # Content management and generation
│   ├── gamification-service/# Reward systems and achievements
│   ├── iot-service/         # IoT device integration
│   └── shared/              # Shared libraries and utilities
├── frontend/                # Frontend applications
│   ├── mobile-app/          # React Native mobile application
│   └── web-platform/        # Next.js web application
└── infrastructure/          # Infrastructure as Code
    ├── kubernetes/         # K8s deployment manifests
    └── terraform/          # Cloud infrastructure provisioning
```

## Prerequisites

- Docker and Docker Compose
- Node.js 18+ and npm/yarn
- Python 3.10+
- PostgreSQL 15+
- MongoDB 6+
- Redis 7+

## Quick Start

1. **Clone the repository**
   ```bash
   git clone https://github.com/your-username/ecolearn-ai-platform.git
   cd ecolearn-ai-platform
   ```

2. **Set up environment variables**
   ```bash
   cp .env.example .env
   # Update the .env file with your configuration
   ```

3. **Start the development environment**
   ```bash
   docker-compose up -d
   ```

4. **Access the applications**
   - Web Platform: http://localhost:3000
   - API Documentation: http://localhost:8000/docs
   - Kong Admin: http://localhost:8001

## Testing

Run the test suite:

```bash
# Run all tests
npm test

# Run specific test suite
npm test -- path/to/test.spec.js
```

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Contact

For any questions or feedback, please reach out to [your-email@example.com](mailto:your-email@example.com)

---

<div align="center">
  Made with ❤️ by the EcoLearn Team
</div>