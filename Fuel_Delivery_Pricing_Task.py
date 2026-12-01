#!/usr/bin/env python
#coding: utf-8
import csv
import json
from datetime import datetime
import logging
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

Path('output').mkdir(parents = True, exist_ok = True)


def read_json_file():
    with open('shipments.json', 'r') as json_file:
        return json.load(json_file)

def date_convert(
        data, shipment, error
):
    formats = ["%d/%m/%Y", "%Y-%m-%d", "%d.%m.%Y", "%Y/%m/%d", "%Y.%m.%d", "%d-%m-%Y"]
    for date in formats:
        try:
            return datetime.strptime(data, date).date()
        except ValueError:
            pass
    error.append({
        'ShipmentID': shipment, 'ErrorCode': 'INVALID_DATE'
    })
    return None

def decimals(
        value
):
    return Decimal(str(value)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def calculate_total_cost(
        vat_rate, data, result, error, custom_gasoline
):
    delivery_price = Decimal('1.80')
    big_discount = Decimal('0.10')
    second_discount = Decimal('0.05')
    excise = {
        'GASOLINE': Decimal('0.47'),
        'DIESEL': Decimal('0.33'),
        'LPG': Decimal('0.18')
    }
    tax = 'PRIVATE'
    vat_tax_date = datetime.strptime("2024-01-01", "%Y-%m-%d").date()
    small_load_fee = Decimal('150.00')
    required_fields =['id', 'type', 'client', 'date', 'volume', 'distance', 'basePrice']
    duplicate_id=set()

    for times in data:

        missing_field= [field for field in required_fields if field not in times]

        if missing_field:
            error.append({
                'ShipmentID': times.get('id', ''), 'ErrorCode': 'MISSING_FIELD'
            })
            continue

        if not isinstance(times['volume'], (int, float)) or times['volume'] < 0:
            error.append({
                'ShipmentID': times.get('id', ''), 'ErrorCode': 'INVALID_VALUE'
            })
            continue

        client_date = date_convert(times['date'], times.get('id', ''), error)

        if client_date is None:
            continue

        if times['type'] not in excise:
            error.append(
                {'ShipmentID': times.get('id', ''), 'ErrorCode': 'UNKNOWN_TYPE'}
            )
            continue
        if times.get('id') in duplicate_id:
            error.append({
                'ShipmentID': times.get('id'), 'ErrorCode': 'DUPLICATE_ID'
            })
            continue
        duplicate_id.add(times['id'])

        if custom_gasoline is not None:
            excise['GASOLINE'] = custom_gasoline

        volume = Decimal(str(times['volume']))
        base_price = Decimal(str(times['basePrice']))
        distance = Decimal(str(times['distance']))


        if times['volume'] >= 20000:
            discount = big_discount
            fee = 0

        elif times['volume'] >= 5000:
            discount = second_discount
            fee = 0

        elif times['volume'] <= 1000:
            discount = 0
            fee = small_load_fee

        elif times['volume'] > 1000 and times['volume'] < 5000:
            discount = 0
            fee = 0

        net_fuel_price = decimals(volume * base_price * (Decimal('1') - discount))
        logistics_cost = decimals(distance * delivery_price + Decimal(str(fee)))
        excise_cost = volume * excise[times['type']]

        if times['client'] == tax:

            if client_date >= vat_tax_date:
                vat = decimals((net_fuel_price + logistics_cost + excise_cost) * vat_rate['vat_after'])

            else:
                vat = decimals((net_fuel_price + logistics_cost + excise_cost) * vat_rate['vat_before'])
            total_tax = vat + excise_cost

        else:
            total_tax = excise_cost
        grand_total = net_fuel_price + logistics_cost + total_tax

        result.append({
            'ShipmentID': times['id'],
            'NetFuelPrice': net_fuel_price,
            'LogisticsCost': logistics_cost,
            'TotalTax': total_tax,
            'GrandTotal': grand_total
        })
    return result

def output(
        result,
        error,
        task
):
    name_surname = 'Emilius_Liachovic'
    filepath = f'output/{task}.csv'
    errorpath = 'output/errors.csv'
    names = [
        'ShipmentID',
        'NetFuelPrice',
        'LogisticsCost',
        'TotalTax',
        'GrandTotal',
    ]
    errornames = [
        'ShipmentID',
        'ErrorCode'
    ]

    value_fields = {'NetFuelPrice',
                    'LogisticsCost',
                    'TotalTax',
                    'GrandTotal'
                    }

    with open(filepath, 'w', newline='', encoding='utf-8') as f:

        f.write(f'{name_surname}\n {task}:Start\n')
        writer = csv.DictWriter(f, fieldnames=names)
        writer.writeheader()

        for row in result:

            formatted_row = dict(row)

            for col in value_fields:

                formatted_row[col] = f'{decimals(row[col]):.2f}'
            writer.writerow(formatted_row)
        f.write(f" {task}: End\n")

    with open(errorpath, 'w', newline='', encoding='utf-8') as f:
        f.write(f'{name_surname}\n')
        writer = csv.DictWriter(f, fieldnames=errornames)
        writer.writeheader()

        for err in error:
            writer.writerow(err)


def get_custom():

    while True:
        try:
            custom_vat = Decimal(input('Enter custom VAT rate for Private clients (%): '))

            if custom_vat < 0:
                print('VAT cannot be negative')
                continue

            custom_gasoline = Decimal(input('Enter custom Excise rate for Gasoline: '))

            if custom_gasoline < 0:
                print('Excise cannot be negative')
                continue
            return custom_vat / 100, custom_gasoline

        except (ValueError, ArithmeticError):
            print('Must be number')


def main():
    vat_rate = {
        'vat_before': Decimal('0.21'),
        'vat_after': Decimal('0.23'),
    }
    custom_gasoline = None
    error = []
    result = []
    data = read_json_file()
    result = calculate_total_cost(vat_rate, data, result, error, custom_gasoline)
    output(result, error, 'Task1')
    custom_vat, custom_gasoline = get_custom()
    vat_rate['vat_after'] = custom_vat
    vat_rate['vat_before'] = custom_vat
    result = []
    error = []
    result = calculate_total_cost(vat_rate, data, result, error, custom_gasoline)
    output(result, error, 'Task2')

main()