# 🔐 PII Storage Service

Сервис хранения персональных данных.

**КРИТИЧНО: Деплоится ТОЛЬКО на территории РФ (Selectel)!**

## Deployment

```bash
# На Selectel сервере
cd /opt/coffee-ai/pii-storage

# Конфигурация
cp .env.example .env
nano .env

# Инициализация S3
python scripts/init_selectel_s3.py

# Запуск
docker-compose -f docker-compose.selectel.yml up -d

# Проверка
curl http://localhost:9000/health
