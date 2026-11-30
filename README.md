# embinotec-esphome-ir_library

IR-library for embinotec-esphome-ir_booster project


## Cathegories

- LIGHT
  - LIGHTBULB

## Examples

Example: new devices

```yaml
button:
  - platform: template
    name: "${ir_prefix} Power"
    on_press:
      - remote_transmitter.transmit_nec:
          address: ${ir_addr}
          command: 0x00
```

## integration into ir-booster

```yaml
substitutions:
  ir_prefix: "LED"
  ir_addr: "0x0000"

packages:
  led24:
    url: https://github.com/embinotec/embinotec-esphome-ir_booster
    ref: master
    files: [remote/OSRAM/LIGHT-24btn.yaml]
    refresh: 1d
```