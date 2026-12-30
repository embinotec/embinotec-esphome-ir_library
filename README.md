# embinotec-esphome-ir_library

IR-library for embinotec-esphome-ir_booster project

## Cathegories

- LIGHT
  - LIGHTBULB
  - STRIP
  - LAMP
  - OUTDOOR
  - CANDLE
- FAN
- CLIMATE
- MULTIMEDIA
  - TV
  - BEAMER

## Examples

Example: new devices

```yaml
button:
  - platform: template
    name: "${ir_prefix} on"
    id: power
    ## device id to groups buttons in a device in HomeAssistant
    device_id: candle_flyingcandle_3btn
    ## to group buttons in webserver at ir-booster.local | id must be differnt from device_id
    web_server:
      sorting_group_id: candle_flyingcandle_3btn_sorting
      sorting_weight: 1 
    on_press:
      - remote_transmitter.transmit_nec:
          address: ${ir_addr}
          command: 0x00
  
## ------ Light: Ein/Aus über die Buttons ------
output:
  - platform: template
    id: candle_flyingcandle_3btn_out
    type: binary
    write_action:
      - if:
          condition:
            lambda: 'return state;'
          then:
            - button.press: candle_flyingcandle_3btn_on
          else:
            - button.press: candle_flyingcandle_3btn_off

light:
  - platform: binary
    id: candle_flyingcandle_3btn_light
    name: "${ir_prefix} light"
    device_id: candle_flyingcandle_3btn
    web_server:
      sorting_group_id: candle_flyingcandle_3btn_sorting
      sorting_weight: 1
    output: candle_flyingcandle_3btn_out
    restore_mode: ALWAYS_OFF


```

## integration into ir-blaster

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

web_server:
  version: 3
  sorting_groups:
    - id: osram_light_24btn_sorting
      name: OSRAM lightbulb
      sorting_weight: 20

esphome:
  devices:
    - id: osram_light_24btn
      name: OSRAM-lightbulb
```
