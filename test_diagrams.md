# Aerodynamics — Diagram Test Document

## Flowchart: Lift Generation Process

```mermaid
graph TD
    A[Airflow approaches wing] --> B{Angle of attack > 0?}
    B -->|Yes| C[Air accelerates over upper surface]
    B -->|No| D[Symmetric flow, no lift]
    C --> E[Pressure drops above wing]
    E --> F[Pressure differential creates lift]
    F --> G[L = 0.5 * ρ * V² * S * C_L]
    D --> H[No lift generated]
```

## Sequence Diagram: Aircraft Control Loop

```mermaid
sequenceDiagram
    participant P as Pilot
    participant FCS as Flight Control System
    participant A as Actuators
    participant S as Sensors
    P->>FCS: Stick input (pitch command)
    FCS->>S: Read current attitude
    S-->>FCS: Pitch, roll, yaw data
    FCS->>A: Adjust elevator deflection
    A-->>S: New control surface position
    S-->>FCS: Updated attitude feedback
    FCS-->>P: Haptic feedback (trim change)
```

## Math Still Works

The lift equation with LaTeX:

$$L = C_L \cdot \frac{1}{2} \rho V^2 S$$

where $C_L$ is the lift coefficient, $\rho$ is air density, $V$ is true airspeed, and $S$ is wing planform area.

## Class Diagram: Aircraft Hierarchy

```mermaid
classDiagram
    class Aircraft {
        +String registration
        +String model
        +int maxAltitude
        +fly()
        +land()
    }
    class Fighter {
        +int weaponsCount
        +engage()
    }
    class Transport {
        +int cargoCapacity
        +loadCargo()
    }
    class Helicopter {
        +int rotorBlades
        +hover()
    }
    Aircraft <|-- Fighter
    Aircraft <|-- Transport
    Aircraft <|-- Helicopter
```

## Table Still Works

| Aircraft Type | Max Altitude | Cruise Speed |
|---------------|-------------|-------------|
| Fighter | 60,000 ft | Mach 1.8 |
| Transport | 35,000 ft | 450 kt |
| Helicopter | 15,000 ft | 150 kt |