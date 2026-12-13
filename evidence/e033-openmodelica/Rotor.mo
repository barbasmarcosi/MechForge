// E033: the E017 rotor and pendulum written in Modelica (no library needed).
model Rotor "I*dw/dt = T - c*w; closed form w(t) = 4 - 3*exp(-0.5*t) for these values"
  parameter Real I = 0.02, T = 0.04, c = 0.01;
  Real theta(start = 0, fixed = true);
  Real w(start = 1, fixed = true);
equation
  der(theta) = w;
  I * der(w) = T - c * w;
end Rotor;

model Pendulum "E017 forward_pendulum: 1 kg at 0.1 m from the pivot, I_com 0.02, gravity -y"
  parameter Real m = 1, Ic = 0.02, L = 0.1, g = 9.81, T = 0.04, c = 0.01;
  Real theta(start = 0, fixed = true);
  Real w(start = 1, fixed = true);
  Real work(start = 0, fixed = true);
equation
  der(theta) = w;
  (Ic + m * L^2) * der(w) = T - c * w - m * g * L * cos(theta);
  der(work) = (T - c * w) * w;
end Pendulum;
