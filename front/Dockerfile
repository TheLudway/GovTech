FROM node:22-slim

WORKDIR /app

# Capa de dependencias por separado de la del código: cambiar solo src/ no reinstala nada.
COPY package.json package-lock.json ./
RUN npm ci

COPY . .

EXPOSE 4200

CMD ["npm", "start", "--", "--host", "0.0.0.0", "--port", "4200"]
