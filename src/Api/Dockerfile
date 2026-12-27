# -----------------------------------
# 1. Frontend (React) build stage
# -----------------------------------
FROM node:20 AS frontend-build
WORKDIR /src
# Install dependencies (copy package.json first so the layer is cached)
COPY src/Web/package*.json ./Web/
WORKDIR /src/Web
RUN npm ci

# Copy the React source code and build
COPY src/Web/ ./
RUN npm run build

# -----------------------------------
# 2. Backend (.NET) build stage
# -----------------------------------
FROM mcr.microsoft.com/dotnet/sdk:10.0 AS backend-build
WORKDIR /src

# Restore the .NET dependencies
COPY src/Api/*.csproj ./Api/
WORKDIR /src/Api
RUN dotnet restore

# Copy the .NET source code
COPY src/Api/ ./
COPY --from=frontend-build /src/Web/dist ./wwwroot

# Release build (output includes wwwroot)
RUN dotnet publish -c Release -o /app/out

# -----------------------------------
# 3. Runtime stage
# -----------------------------------
FROM mcr.microsoft.com/dotnet/aspnet:10.0
WORKDIR /app
COPY --from=backend-build /app/out .

# Start the application
ENTRYPOINT ["dotnet", "CloudNativeApp.dll"]
